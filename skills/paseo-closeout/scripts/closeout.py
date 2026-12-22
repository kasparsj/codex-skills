"""Close the calling Paseo workspace after the requesting turn ends."""
import argparse
import ctypes
from contextlib import ExitStack
import fcntl
import hashlib
import re
import shutil
import stat
import struct
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def paseo(*args):
    out = subprocess.check_output(["paseo", *args, "--json"], text=True, timeout=30)
    return json.loads(out)


def one(rows, key, value):
    found = [row for row in rows if row[key] == value]
    require(value and len(found) == 1, f"Cannot identify {key} {value}")
    return found[0]


def caller(wid):
    agent = one(paseo("ls", "--global", "--background"), "id", os.environ["PASEO_AGENT_ID"])
    require(agent["workspaceId"] == wid and agent["lastUserMessageAt"], "Wrong caller")
    return agent


def workspaces():
    return paseo("workspace", "ls", "--background")


def project(pid):
    return one(paseo("project", "ls"), "projectId", pid)


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


LOCKS = ".omx-state-locks"
MARKER = LOCKS + ".identity.json"


def darwin_attribute(fd, common=0, volume=0):
    """Read one Darwin attribute from the opened object (sys/attr.h)."""
    class AttrList(ctypes.Structure):
        _fields_ = [("bitmapcount", ctypes.c_uint16), ("reserved", ctypes.c_uint16),
                    ("commonattr", ctypes.c_uint32), ("volattr", ctypes.c_uint32),
                    ("dirattr", ctypes.c_uint32), ("fileattr", ctypes.c_uint32),
                    ("forkattr", ctypes.c_uint32)]

    attrs = AttrList(5, 0, common, volume, 0, 0, 0)
    buffer = ctypes.create_string_buffer(256)
    libc = ctypes.CDLL(None, use_errno=True)
    require(libc.fgetattrlist(fd, ctypes.byref(attrs), buffer, len(buffer), 0) == 0,
            "Cannot read OMX Darwin filesystem identity")
    size, = struct.unpack_from("=I", buffer)
    require(4 <= size <= len(buffer), "Invalid OMX Darwin filesystem identity")
    return buffer.raw[4:size]


def darwin_birth_ns(fd):
    raw = darwin_attribute(fd, common=0x200)  # ATTR_CMN_CRTIME
    require(len(raw) == 16, "Invalid OMX Darwin birth time")
    seconds, nanos = struct.unpack("=qq", raw)
    require(seconds > 0 and 0 <= nanos < 1000000000, "Invalid OMX Darwin birth time")
    return seconds * 1000000000 + nanos


def darwin_boot_ns():
    value = subprocess.check_output(["/usr/sbin/sysctl", "-n", "kern.boottime"], text=True)
    match = re.match(r"^\{ sec = ([1-9][0-9]*), usec = ([0-9]+) \}", value)
    require(match and int(match[2]) < 1000000, "Cannot establish current OMX boot time")
    return int(match[1]) * 1000000000 + int(match[2]) * 1000


def darwin_identity(fd, info):
    # ATTR_VOL_INFO | ATTR_VOL_FSTYPENAME, ATTR_VOL_CAPABILITIES, ATTR_VOL_UUID.
    filesystem = darwin_attribute(fd, volume=0x80100000)
    require(len(filesystem) >= 8, "Invalid OMX filesystem type")
    offset, size = struct.unpack_from("=iI", filesystem)
    require(offset >= 8 and size == 5 and filesystem[offset:offset + size] == b"apfs\0",
            "OMX durable identity requires APFS")
    caps = darwin_attribute(fd, volume=0x80020000)
    require(len(caps) == 32, "Invalid OMX volume capabilities")
    format_caps, _, _, _, format_valid, _, _, _ = struct.unpack("=8I", caps)
    require(format_caps & format_valid & 1, "OMX volume lacks persistent object IDs")
    volume = darwin_attribute(fd, volume=0x80040000)
    require(len(volume) == 16 and any(volume), "Missing OMX persistent volume UUID")
    require(0 < info.st_ino <= (1 << 53) - 1, "Invalid OMX directory inode")
    return dict(version=2, volume=volume.hex(), ino=info.st_ino, birthNs=str(darwin_birth_ns(fd)))


def canonical_bytes(identity):
    return (json.dumps(identity, separators=(",", ":")) + "\n").encode()


def validate_namespace_marker(raw, identity, directory_fd, marker_fd, info):
    if sys.platform == "darwin":
        durable = darwin_identity(directory_fd, info)
        if raw == canonical_bytes(durable):
            return
        if raw == canonical_bytes(identity):
            boot = darwin_boot_ns()
            require(darwin_birth_ns(directory_fd) > boot and darwin_birth_ns(marker_fd) > boot,
                    "OMX legacy namespace identity ambiguous across boot")
            return
        raise SystemExit("OMX namespace identity mismatch (legacy or durable identity unproven)")
    require(raw == canonical_bytes(identity), "OMX namespace identity mismatch")


def pinned_fd(path, stack, flags=0):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | flags)
    stack.callback(os.close, fd)
    require(os.path.samestat(path.lstat(), os.fstat(fd)), "OMX namespace changed")
    return fd


def rename_exclusive(source_fd, destination_fd, name):
    """Move a lock path between pinned directories, without replacing an entry."""
    libc = ctypes.CDLL(None, use_errno=True)
    leaf = os.fsencode(name)
    if sys.platform == "darwin":
        result = libc.renameatx_np(source_fd, leaf, destination_fd, leaf, 4)  # RENAME_EXCL
    elif sys.platform == "linux":
        args = (source_fd, leaf, destination_fd, leaf, 1)  # RENAME_NOREPLACE
        if hasattr(libc, "renameat2"):
            result = libc.renameat2(*args)
        else:
            # Linux x86_64 and arm64 native syscall numbers, including musl.
            numbers = {"x86_64": 316, "aarch64": 276}
            number = numbers.get(os.uname().machine)
            require(number is not None, "Exclusive OMX rename unavailable on this architecture")
            libc.syscall.restype = ctypes.c_long
            result = libc.syscall(ctypes.c_long(number), *args)
    else:
        raise SystemExit("Exclusive OMX rename unavailable")
    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), name)


def directory_identity(info):
    return dict(dev=info.st_dev, ino=info.st_ino)


def same_directory(path, fd, identity):
    try:
        visible, opened = path.lstat(), os.fstat(fd)
        return (stat.S_ISDIR(visible.st_mode) and stat.S_ISDIR(opened.st_mode)
                and directory_identity(visible) == identity == directory_identity(opened))
    except OSError:
        return False


def lock_fingerprint(meta):
    return dict(dev=meta.st_dev, ino=meta.st_ino, mode=meta.st_mode, uid=meta.st_uid,
                nlink=meta.st_nlink, size=meta.st_size, mtime_ns=meta.st_mtime_ns)


def inspect_locks(root, stack, acquire=True):
    directory, marker = root / LOCKS, root / MARKER
    if not any(os.path.lexists(p) for p in (directory, marker)):
        return {}
    info = directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and not info.st_mode & 0o022, "Unsafe OMX directory")
    directory_fd = pinned_fd(directory, stack, os.O_DIRECTORY)
    require(os.path.samestat(info, os.fstat(directory_fd)), "OMX namespace changed")
    identity = dict(dev=info.st_dev, ino=info.st_ino)
    files, pins, leases = {}, {}, {}
    entries = set(directory.iterdir())
    for path in [marker, *sorted(entries)]:
        meta = path.lstat()
        name = str(path.relative_to(root))
        if path != marker and re.fullmatch(r"[a-f0-9]{64}\.lock", path.name):
            require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.getuid()
                    and not meta.st_mode & 0o002
                    and (not meta.st_mode & 0o020 or not info.st_mode & 0o077)
                    and path.with_suffix(".mutex") in entries and not any(path.iterdir()),
                    f"Active or unknown OMX lease: {path}")
            fd = pinned_fd(path, stack, os.O_DIRECTORY)
            leases[name] = lock_fingerprint(meta)
        else:
            require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_uid == os.getuid()
                    and not meta.st_mode & 0o022, f"Unsafe OMX file: {path}")
            fd = pinned_fd(path, stack)
            files[name] = lock_fingerprint(meta)
            if path == marker:
                require(meta.st_size < 256, "OMX namespace identity mismatch")
                raw = os.read(fd, 256)
                require(len(raw) == meta.st_size, "OMX namespace marker changed")
                validate_namespace_marker(raw, identity, directory_fd, fd, info)
            else:
                require(re.fullmatch(r"[a-f0-9]{64}\.mutex", path.name) and meta.st_size == 0,
                        f"Unknown OMX lock: {path}")
                if acquire:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise SystemExit(f"Active OMX mutex: {path}")
        require(lock_fingerprint(meta) == lock_fingerprint(os.fstat(fd)), "OMX namespace changed")
        pins[path] = fd
    require(entries == set(directory.iterdir()), "OMX namespace changed")
    directory_meta = lock_fingerprint(info)
    require(lock_fingerprint(directory.lstat()) == directory_meta == lock_fingerprint(os.fstat(directory_fd)),
            "OMX namespace changed")
    for path, fd in pins.items():
        expected = files.get(str(path.relative_to(root)), leases.get(str(path.relative_to(root))))
        require(lock_fingerprint(path.lstat()) == expected == lock_fingerprint(os.fstat(fd)),
                "OMX namespace changed")
        if path != marker and path.suffix == ".lock":
            require(not any(path.iterdir()), "Active or unknown OMX lease")
    return dict(identity=identity, directory=directory_meta, files=files, leases=leases, marker=raw.hex())


def recheck_locks(root, expected):
    # The caller still holds every original mutex and descriptor.
    with ExitStack() as stack:
        require(inspect_locks(root, stack, acquire=False) == expected, "OMX locks changed")


def check_git(root, locks):
    status = subprocess.check_output(["git", "--no-optional-locks", "-C", root, "status", "--porcelain=v1",
                                      "-z", "--untracked-files=all"])
    dirty = set(status.split(b"\0")) - {b""}
    allowed = {b"?? " + os.fsencode(name) for name in locks.get("files", {})}
    require(not dirty - allowed, f"Dirty worktree: {dirty - allowed}")
    if locks:
        require(not git(root, "ls-files", "--", LOCKS, MARKER), "Tracked OMX locks")
    return bool(dirty)


def evidence_fingerprint(info):
    return (*lock_fingerprint(info).values(), info.st_gid, info.st_ctime_ns)


def evidence_tree(directory, hash_files=True):
    """Collect content hashes and metadata together, or just verify metadata."""
    result, metadata = {}, {}
    require(stat.S_ISDIR(directory.lstat().st_mode), "Unsafe .omx root")
    pending = [directory]
    while pending:
        path = pending.pop()
        key = path.relative_to(directory)
        info = path.lstat()
        mode = info.st_mode
        metadata[key] = evidence_fingerprint(info)
        if stat.S_ISLNK(mode):
            if hash_files:
                result[key] = ("link", os.readlink(path))
        elif stat.S_ISDIR(mode):
            if hash_files and path != directory:
                result[key] = ("dir",)
            pending.extend(path.iterdir())
        else:
            require(stat.S_ISREG(mode), f"Unsupported OMX evidence: {path}")
            if hash_files:
                digest = hashlib.sha256()
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                with os.fdopen(fd, "rb") as stream:
                    require(evidence_fingerprint(os.fstat(fd)) == metadata[key], "OMX evidence changed")
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                    require(evidence_fingerprint(os.fstat(fd)) == metadata[key], "OMX evidence changed")
                result[key] = ("file", digest.hexdigest())
    # Directory metadata detects newly created or removed entries during traversal.
    for key, observed in metadata.items():
        require(evidence_fingerprint((directory / key).lstat()) == observed, "OMX evidence changed")
    return result, metadata


def manifest(directory):
    return evidence_tree(directory)[0]


def snapshot(wid, pid, last):
    parent = project(pid)
    rows = workspaces()
    target = one(rows, "workspaceId", wid)
    root = Path(target["cwd"]).resolve(strict=True)
    source = Path(parent["path"]).resolve(strict=True)
    require(target["isolation"] == "worktree" and target["project"] == parent["name"]
            and parent["name"], "Expected a project worktree")
    require(source != root,
            f"Workspace {wid} is registered as its own project root ({pid}) at {root}. "
            "Verify the main Git checkout and its Paseo project ID before retrying. "
            "Closeout stopped before archive or project removal.")
    require(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root
            and git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
            == git(source, "rev-parse", "--path-format=absolute", "--git-common-dir"),
            "Git checkout mismatch")
    with ExitStack() as stack:
        root_fd = pinned_fd(root, stack, os.O_DIRECTORY)
        root_identity = directory_identity(os.fstat(root_fd))
        locks = inspect_locks(root, stack)
        move = check_git(root, locks)
        require(same_directory(root, root_fd, root_identity), "Worktree root changed")
    evidence = root / ".omx"
    require(not os.path.lexists(evidence) or stat.S_ISDIR(evidence.lstat().st_mode),
            "Unsafe .omx root")
    backups = (Path.home() / ".paseo" / "closeout-backups").resolve()
    require(not backups.is_relative_to(root), "Backup inside worktree")
    siblings = [r for r in rows if r["workspaceId"] != wid and r["project"] == parent["name"]]
    return dict(workspace=wid, root=str(root), root_identity=root_identity, head=git(root, "rev-parse", "HEAD"),
                locks=locks, move_locks=move, evidence=evidence.is_dir(),
                backups=str(backups), parent=parent, remove_parent=last and not siblings)


def close(plan, message):
    wid, parent = plan["workspace"], plan["parent"]
    pid = parent["projectId"]
    require(snapshot(wid, pid, plan["remove_parent"]) == plan, "Target or siblings changed")
    root = Path(plan["root"])
    evidence = root / ".omx"
    if plan["evidence"] or plan["move_locks"]:
        backups = Path(plan["backups"])
        backups.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(dir=backups, prefix=plan["head"][:12] + "-"))
        print("Closeout backup:", backup)
        if plan["evidence"]:
            expected = manifest(evidence)
            shutil.copytree(evidence, backup / ".omx", symlinks=True)
            require(manifest(backup / ".omx") == expected, "OMX backup verification failed")
            print("Verified .omx backup")
        require(snapshot(wid, pid, plan["remove_parent"]) == plan, "Target changed during backup")
    if plan["evidence"]:
        require(manifest(evidence) == expected, "OMX evidence changed")
    else:
        require(not os.path.lexists(evidence), "New OMX evidence")
    with ExitStack() as stack:
        root_fd = pinned_fd(root, stack, os.O_DIRECTORY)
        root_identity = plan["root_identity"]
        require(same_directory(root, root_fd, root_identity), "Worktree root changed")
        if plan["move_locks"]:
            backup_fd = pinned_fd(backup, stack, os.O_DIRECTORY)
            backup_identity = directory_identity(os.fstat(backup_fd))
        require(inspect_locks(root, stack) == plan["locks"], "OMX locks changed")
        moved = []
        try:
            agent = caller(wid)
            require(agent["status"] == "idle" and agent["lastUserMessageAt"] == message,
                    "Caller resumed, canceled")
            recheck_locks(root, plan["locks"])
            if plan["move_locks"]:
                for name in (LOCKS, MARKER):
                    require(same_directory(root, root_fd, root_identity), "Worktree root changed")
                    require(same_directory(backup, backup_fd, backup_identity), "Backup root changed")
                    rename_exclusive(root_fd, backup_fd, name)
                    moved.append(name)
                recheck_locks(backup, plan["locks"])
            def check_local_state():
                require(same_directory(root, root_fd, root_identity), "Worktree root changed")
                check_git(root, {})
                require(git(root, "rev-parse", "HEAD") == plan["head"], "HEAD changed")
                if plan["move_locks"]:
                    require(same_directory(backup, backup_fd, backup_identity), "Backup root changed")
                    recheck_locks(backup, plan["locks"])
                elif plan["locks"]:
                    recheck_locks(root, plan["locks"])
                if plan["move_locks"] or not plan["locks"]:
                    require(not any(os.path.lexists(root / name) for name in (LOCKS, MARKER)),
                            "OMX locks appeared during closeout")

            agent = caller(wid)
            require(agent["status"] == "idle" and agent["lastUserMessageAt"] == message,
                    "Caller resumed, canceled")
            if plan["evidence"]:
                observed, metadata = evidence_tree(evidence)
                require(observed == expected, "OMX evidence changed")
            else:
                require(not os.path.lexists(evidence), "New OMX evidence")
            check_local_state()

            # An IPC query can take time. Veto new user activity after hashing,
            # then recheck local state without any further daemon query or full hash.
            agent = caller(wid)
            require(agent["status"] == "idle" and agent["lastUserMessageAt"] == message,
                    "Caller resumed, canceled")
            check_local_state()
            if plan["evidence"]:
                require(evidence_tree(evidence, hash_files=False)[1] == metadata,
                        "OMX evidence changed")
            else:
                require(not os.path.lexists(evidence), "New OMX evidence")
            require(same_directory(root, root_fd, root_identity), "Worktree root changed")
            result = paseo("workspace", "archive", wid)
        finally:
            if moved:
                if not same_directory(root, root_fd, root_identity):
                    print("Original worktree root changed or absent, locks retained in backup")
                elif not same_directory(backup, backup_fd, backup_identity):
                    print("Backup root changed, restoration stopped")
                elif any(os.path.lexists(root / name) for name in moved):
                    print("OMX paths recreated, original locks retained in backup")
                else:
                    for name in reversed(moved):
                        require(same_directory(root, root_fd, root_identity), "Worktree root changed during restoration")
                        require(same_directory(backup, backup_fd, backup_identity), "Backup root changed during restoration")
                        rename_exclusive(backup_fd, root_fd, name)
    print(result)
    require(result["workspaceId"] == wid and result["status"] == "archived"
            and result["archivedAt"], "Archive unconfirmed")
    rows = workspaces()
    require(all(r["workspaceId"] != wid for r in rows), "Archive unverified")
    print("Workspace archived. Worktree still present:", Path(plan["root"]).exists())
    if not plan["remove_parent"]:
        print("Parent retained")
        return
    require(project(pid) == parent, "Project changed")
    # CLI rows expose project names only. Any matching name vetoes deletion.
    require(all(r["project"] and r["project"] != parent["name"] for r in workspaces()),
            "Possible sibling, parent retained")
    print(paseo("project", "delete", pid))
    require(all(p["projectId"] != pid for p in paseo("project", "ls")), "Removal unverified")
    print("Parent removed from Paseo")


def wait_and_close(plan, message):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        agent = caller(plan["workspace"])
        require(agent["lastUserMessageAt"] == message, "New message, canceled")
        if agent["status"] == "idle":
            close(plan, message)
            return
        require(agent["status"] == "running", "Unexpected agent state")
        time.sleep(2)
    raise SystemExit("Caller still active, canceled")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_id")
    parser.add_argument("--last", action="store_true")
    parser.add_argument("--queue", action="store_true")
    parser.add_argument("--preview-workspace", metavar="ID", help="Read-only preview of an explicit local workspace")
    args = parser.parse_args()
    require(args.preview_workspace is None or bool(args.preview_workspace), "Missing preview workspace")
    require(not (args.preview_workspace is not None and args.queue), "Explicit workspace is preview-only")
    require(not os.getenv("PASEO_HOST"), "Local daemon only")
    wid = args.preview_workspace or os.environ["PASEO_WORKSPACE_ID"]
    plan = snapshot(wid, args.project_id, args.last)
    if args.preview_workspace:
        print(json.dumps(dict(plan, preview_only=True)))
        return
    require(Path.cwd().is_relative_to(plan["root"]), "Outside current worktree")
    agent = caller(wid)
    print(json.dumps(plan))
    if args.queue:
        with tempfile.NamedTemporaryFile(prefix="paseo-closeout-", delete=False) as log:
            worker = subprocess.Popen(
                [sys.executable, "-u", str(Path(__file__).resolve()), "--worker"],
                cwd=Path.home(), start_new_session=True, stdin=subprocess.PIPE,
                stdout=log, stderr=subprocess.STDOUT, text=True)
            with worker.stdin:
                json.dump([plan, agent["lastUserMessageAt"]], worker.stdin)
            print("Queued. Log:", log.name)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        wait_and_close(*json.load(sys.stdin))
    else:
        main()
