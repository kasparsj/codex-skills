"""Close the calling Paseo workspace after the requesting turn ends."""
import argparse
from contextlib import ExitStack
import fcntl
import hashlib
import re
import shutil
import stat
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


def inspect_locks(root, stack):
    directory, marker = root / LOCKS, root / MARKER
    if not any(os.path.lexists(p) for p in (directory, marker)):
        return {}
    info = directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), "Unsafe OMX directory")
    identity = dict(dev=info.st_dev, ino=info.st_ino)
    files = {}
    entries = set(directory.iterdir())
    for path in [marker, *sorted(entries)]:
        meta = path.lstat()
        if path != marker and re.fullmatch(r"[a-f0-9]{64}\.lock", path.name):
            require(stat.S_ISDIR(meta.st_mode) and path.with_suffix(".mutex") in entries
                    and not any(path.iterdir()),
                    f"Active or unknown OMX lease: {path}")
            continue
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_uid == os.getuid(),
                f"Unsafe OMX file: {path}")
        if path == marker:
            require(meta.st_size < 128 and path.read_bytes() == (json.dumps(identity, separators=(",", ":")) + "\n").encode(),
                    "OMX namespace identity mismatch")
        else:
            require(re.fullmatch(r"[a-f0-9]{64}\.mutex", path.name) and meta.st_size == 0,
                    f"Unknown OMX lock: {path}")
            handle = stack.enter_context(os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb"))
            require(os.path.samestat(meta, os.fstat(handle.fileno())), "OMX mutex changed")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit(f"Active OMX mutex: {path}")
        files[str(path.relative_to(root))] = meta.st_ino
    require(entries == set(directory.iterdir()), "OMX namespace changed")
    return dict(identity=identity, files=files)


def check_git(root, locks):
    status = subprocess.check_output(["git", "-C", root, "status", "--porcelain=v1",
                                      "-z", "--untracked-files=all"])
    dirty = set(status.split(b"\0")) - {b""}
    allowed = {b"?? " + os.fsencode(name) for name in locks.get("files", {})}
    require(not dirty - allowed, f"Dirty worktree: {dirty - allowed}")
    if locks:
        require(not git(root, "ls-files", "--", LOCKS, MARKER), "Tracked OMX locks")
    return bool(dirty)


def manifest(directory):
    result = {}
    require(stat.S_ISDIR(directory.lstat().st_mode), "Unsafe .omx root")
    pending = list(directory.iterdir())
    while pending:
        path = pending.pop()
        key = path.relative_to(directory)
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            result[key] = ("link", os.readlink(path))
        elif stat.S_ISDIR(mode):
            result[key] = ("dir",)
            pending.extend(path.iterdir())
        else:
            require(stat.S_ISREG(mode), f"Unsupported OMX evidence: {path}")
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            result[key] = ("file", digest.hexdigest())
    return result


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
        locks = inspect_locks(root, stack)
        move = check_git(root, locks)
    evidence = root / ".omx"
    require(not os.path.lexists(evidence) or stat.S_ISDIR(evidence.lstat().st_mode),
            "Unsafe .omx root")
    backups = (Path.home() / ".paseo" / "closeout-backups").resolve()
    require(not backups.is_relative_to(root), "Backup inside worktree")
    siblings = [r for r in rows if r["workspaceId"] != wid and r["project"] == parent["name"]]
    return dict(workspace=wid, root=str(root), head=git(root, "rev-parse", "HEAD"),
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
        require(inspect_locks(root, stack) == plan["locks"], "OMX locks changed")
        moved = []
        try:
            agent = caller(wid)
            require(agent["status"] == "idle" and agent["lastUserMessageAt"] == message,
                    "Caller resumed, canceled")
            if plan["move_locks"]:
                for name in (LOCKS, MARKER):
                    (root / name).rename(backup / name)
                    moved.append(name)
            if plan["move_locks"] or not plan["locks"]:
                require(not any(os.path.lexists(root / name) for name in (LOCKS, MARKER)),
                        "OMX locks appeared during closeout")
            check_git(root, {})
            require(git(root, "rev-parse", "HEAD") == plan["head"], "HEAD changed")
            result = paseo("workspace", "archive", wid)
        finally:
            if moved and root.is_dir():
                if any(os.path.lexists(root / name) for name in moved):
                    print("OMX paths recreated, original locks retained in backup")
                else:
                    for name in reversed(moved):
                        (backup / name).rename(root / name)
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
    args = parser.parse_args()
    require(not os.getenv("PASEO_HOST"), "Local daemon only")
    wid = os.environ["PASEO_WORKSPACE_ID"]
    plan = snapshot(wid, args.project_id, args.last)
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
