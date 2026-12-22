"""Run against a disposable Git worktree and a fake Paseo executable."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

skill = Path(__file__).resolve().parents[2] / "skills/paseo-closeout/scripts/closeout.py"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("closeout", skill)
closeout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(closeout)


def refuse(action, message):
    try:
        action()
    except SystemExit as error:
        assert message in str(error), error
    else:
        raise AssertionError("Expected refusal: " + message)


# Simulate device renumbering independently of the real filesystem.
durable = dict(version=2, volume="a" * 32, ino=123, birthNs="9876543210")
old_live = dict(dev=17, ino=123)
new_live = dict(dev=19, ino=123)
with patch.object(closeout.sys, "platform", "darwin"), \
     patch.object(closeout, "darwin_identity", return_value=durable), \
     patch.object(closeout, "darwin_boot_ns", return_value=10):
    def validate(marker, live=new_live):
        closeout.validate_namespace_marker(marker, live, 1, 2, SimpleNamespace(st_ino=123))
    raw = closeout.canonical_bytes(durable)
    validate(raw, old_live)
    validate(raw)
    for replacement in [dict(durable, volume="b" * 32), dict(durable, ino=124),
                        dict(durable, birthNs="9876543211")]:
        with patch.object(closeout, "darwin_identity", return_value=replacement):
            refuse(lambda: validate(raw), "identity mismatch")
    for marker in [b"{}", raw[:-1], raw + b" ", closeout.canonical_bytes(old_live)]:
        refuse(lambda: validate(marker), "identity mismatch")
    with patch.object(closeout, "darwin_birth_ns", side_effect=[11, 12]):
        validate(closeout.canonical_bytes(new_live))
    for birth_times in [[9, 12], [12, 9], [10, 12]]:
        with patch.object(closeout, "darwin_birth_ns", side_effect=birth_times):
            refuse(lambda: validate(closeout.canonical_bytes(new_live)), "ambiguous across boot")
print("Simulated reboot, replacements, malformed and legacy evidence passed")

# Exercise the Linux musl fallback without making a native call on this host.
class MockSyscall:
    def __init__(self):
        self.calls = []

    def __call__(self, number, *args):
        self.calls.append((number.value, args))
        return 0


syscall = MockSyscall()
with patch.object(closeout.sys, "platform", "linux"), \
     patch.object(closeout.ctypes, "CDLL", return_value=SimpleNamespace(syscall=syscall)):
    for machine, number in [("x86_64", 316), ("aarch64", 276)]:
        with patch.object(closeout.os, "uname", return_value=SimpleNamespace(machine=machine)):
            closeout.rename_exclusive(1, 2, "entry")
            assert syscall.calls[-1] == (number, (1, b"entry", 2, b"entry", 1))
    with patch.object(closeout.os, "uname", return_value=SimpleNamespace(machine="unknown")):
        refuse(lambda: closeout.rename_exclusive(1, 2, "entry"), "unavailable on this architecture")
print("Simulated Linux native syscall fallback passed")

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    fake = base / "paseo"
    fake.write_text("""#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
base = Path(__file__).parent
mode = os.environ["CASE"]
log = base / "calls"
calls = log.read_text()
cmd = " ".join(sys.argv[1:-1])
if cmd == "project ls":
    data = [] if "delete" in calls else [dict(projectId="p",name="repo",path=str(base/"wt" if mode == "self-root" else base))]
elif cmd == "workspace ls --background":
    data = [] if "archive" in calls else [dict(workspaceId="w",project="repo",cwd=str(base/"wt"),isolation="worktree")]
    if mode == "hidden" or (mode == "late" and "archive" in calls):
        data.append(dict(workspaceId="other",project="repo",background=True))
elif cmd == "ls --global --background":
    message = "now"
    if mode in ("cancel-final", "replace-root-final", "ignored-lock-final", "evidence-final", "dirty-final"):
        counter = base / "caller-count"
        count = int(counter.read_text()) + 1 if counter.exists() else 1
        counter.write_text(str(count))
        if count == 5:
            if mode == "cancel-final":
                message = "new user activity"
            elif mode == "ignored-lock-final":
                directory = base / "wt/.omx-state-locks"
                (directory / ("b" * 64 + ".mutex")).touch(mode=0o600)
                (directory / ("b" * 64 + ".lock")).mkdir(mode=0o700)
            elif mode == "evidence-final":
                proof = base / "wt/.omx/verification/proof"
                old = proof.stat()
                proof.write_text("alterd")
                os.utime(proof, ns=(old.st_atime_ns, old.st_mtime_ns))
            elif mode == "dirty-final":
                (base / "wt/new-file").touch(mode=0o600)
            else:
                (base / "wt").rename(base / "original-wt")
                (base / "replacement-wt").mkdir()
                (base / "wt").symlink_to(base / "replacement-wt", target_is_directory=True)
    data = [dict(id="a",workspaceId="w",status="idle",lastUserMessageAt=message)]
elif cmd in ("workspace archive w","project delete p"):
    log.write_text(calls + cmd + "\\n")
    if mode in ("remove", "failed"):
        assert not subprocess.check_output(["git", "-C", base/"wt", "status", "--porcelain"])
        assert not (base/"wt/.omx-state-locks").exists()
    if mode == "remove":
        subprocess.run(["git", "-C", base, "worktree", "remove", "wt"], check=True)
    if mode in ("blocked", "failed"):
        sys.exit(1)
    data = dict(workspaceId="w",status="archived",archivedAt="now")
else:
    raise ValueError(cmd)
print(json.dumps(data))
""")
    fake.chmod(0o700)
    env = dict(os.environ, HOME=str(base), PATH=f"{base}:{os.environ['PATH']}", PASEO_HOST="",
               PASEO_AGENT_ID="a", PASEO_WORKSPACE_ID="w")
    for args in (["init", "-q"], ["-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "-qm", "test", "--allow-empty", "--no-gpg-sign"],
                 ["worktree", "add", "-q", "--detach", "wt"]):
        subprocess.run(["git", *args], cwd=base, check=True)
    archive = "workspace archive w\n"
    for case, expected in [("preview", ""), ("hidden", archive), ("late", archive),
                           ("blocked", archive), ("keep", archive),
                           ("last", archive + "project delete p\n"), ("dirty", "")]:
        (base / "calls").write_text("")
        args = [sys.executable, str(skill), "p"]
        if case != "keep":
            args.append("--last")
        if case != "preview":
            args.append("--queue")
        if case == "dirty":
            (base / "wt/untracked").touch()
        result = subprocess.run(args, cwd=base / "wt", env=dict(env, CASE=case),
                                text=True, capture_output=True)
        assert result.returncode == (1 if case == "dirty" else 0), result
        if case not in ("preview", "dirty"):
            log = Path(result.stdout.split("Queued. Log: ")[1].strip())
            end = {"late": "Possible sibling", "blocked": "CalledProcessError",
                   "last": "Parent removed"}.get(case, "Parent retained")
            for _ in range(100):
                if end in log.read_text():
                    break
                time.sleep(.1)
            assert end in log.read_text(), log.read_text()
            log.unlink()
        assert (base / "calls").read_text() == expected, case
        print(case, "passed")

    wt = base / "wt"
    (wt / "untracked").unlink()
    (base / ".git/info/exclude").write_text(".omx/\n")
    evidence = wt / ".omx/verification"
    evidence.mkdir(parents=True)
    (evidence / "proof").write_text("passed")
    (evidence / "link").symlink_to("proof")
    directory = wt / ".omx-state-locks"
    directory.mkdir(mode=0o700)
    marker = wt / ".omx-state-locks.identity.json"
    info = directory.stat()
    identity = json.dumps(dict(dev=info.st_dev, ino=info.st_ino), separators=(",", ":")) + "\n"
    marker.touch(mode=0o600)
    marker.write_text(identity)
    mutex = directory / ("a" * 64 + ".mutex")
    mutex.touch(mode=0o600)
    lease = mutex.with_suffix(".lock")
    previous_umask = os.umask(0o002)
    try:
        lease.mkdir()
    finally:
        os.umask(previous_umask)
    assert lease.stat().st_mode & 0o777 == 0o775
    backups = base / ".paseo/closeout-backups"

    def run(case, error=None):
        args = [sys.executable, str(skill), "p"]
        if case != "preview":
            args.append("--queue")
        result = subprocess.run(args, cwd=wt, env=dict(env, CASE=case), text=True, capture_output=True)
        if error:
            assert result.returncode and error in result.stderr, result
        else:
            assert result.returncode == 0, result
        return result.stdout

    run("self-root", "Workspace w is registered as its own project root (p)")
    assert not backups.exists() and not (base / "calls").read_text()
    assert json.loads(run("preview"))["move_locks"]
    outside_env = dict(env, CASE="preview")
    outside_env.pop("PASEO_AGENT_ID")
    outside_env.pop("PASEO_WORKSPACE_ID")
    args = [sys.executable, str(skill), "p", "--preview-workspace", "w"]
    outside = subprocess.run(args, cwd=base, env=outside_env, text=True, capture_output=True)
    assert outside.returncode == 0 and json.loads(outside.stdout)["preview_only"], outside
    for extra in [["--queue"], ["--preview-workspace", "", "--queue"]]:
        outside = subprocess.run(args + extra, cwd=base, env=outside_env,
                                 text=True, capture_output=True)
        assert outside.returncode and "preview" in outside.stderr, outside
    assert not (base / "calls").read_text()
    marker.chmod(0o666)
    run("preview", "Unsafe OMX file")
    marker.chmod(0o600)
    directory.chmod(0o777)
    run("preview", "Unsafe OMX directory")
    directory.chmod(0o700)
    lease.chmod(0o777)
    run("preview", "Active or unknown OMX lease")
    lease.chmod(0o775)
    directory.chmod(0o755)
    run("preview", "Active or unknown OMX lease")
    directory.chmod(0o700)
    if sys.platform == "darwin":
        with ExitStack() as stack:
            fd = closeout.pinned_fd(directory, stack, os.O_DIRECTORY)
            identity = closeout.canonical_bytes(closeout.darwin_identity(fd, os.fstat(fd))).decode()
        marker.write_text(identity)
        assert json.loads(run("preview"))["move_locks"]
        # The marker is replaced with identical bytes while the original is pinned.
        with ExitStack() as stack:
            original = closeout.inspect_locks(wt, stack)
            replacement = wt / "marker-replacement"
            replacement.touch(mode=0o600)
            replacement.write_text(identity)
            replacement.replace(marker)
            refuse(lambda: closeout.recheck_locks(wt, original), "OMX locks changed")
        # A true directory replacement cannot reuse the original durable marker.
        renamed = wt / "original-locks"
        directory.rename(renamed)
        directory.mkdir(mode=0o700)
        run("preview", "identity mismatch")
        directory.rmdir()
        renamed.rename(directory)
    # Restoration must never overwrite a path created after the presence check.
    move_source = wt / "move-source"
    move_destination = wt / "move-destination"
    move_source.mkdir()
    move_destination.mkdir()
    (move_source / "entry").write_text("original")
    (move_destination / "entry").write_text("concurrent")
    with ExitStack() as stack:
        src_fd = closeout.pinned_fd(move_source, stack, os.O_DIRECTORY)
        dst_fd = closeout.pinned_fd(move_destination, stack, os.O_DIRECTORY)
        try:
            closeout.rename_exclusive(src_fd, dst_fd, "entry")
        except FileExistsError:
            pass
        else:
            raise AssertionError("Overwrote concurrent destination")
    assert (move_source / "entry").read_text() == "original"
    assert (move_destination / "entry").read_text() == "concurrent"
    (move_source / "entry").unlink()
    (move_destination / "entry").unlink()
    move_source.rmdir()
    move_destination.rmdir()
    print("Explicit preview and real filesystem identity passed")
    with mutex.open() as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        run("held", "Active OMX mutex")
    marker.write_text("{}")
    run("identity", "identity mismatch")
    marker.write_text(identity)
    (lease / "owner").touch()
    run("lease", "Active or unknown")
    (lease / "owner").unlink()
    mutex.write_text("valuable")
    run("content", "Unknown OMX lock")
    mutex.unlink()
    mutex.symlink_to(evidence / "proof")
    run("link", "Unsafe OMX file")
    mutex.unlink()
    mutex.touch(mode=0o600)
    (wt / "other").touch()
    run("mixed", "Dirty worktree")
    (wt / "other").unlink()
    assert not backups.exists() and not (base / "calls").read_text()
    print("OMX preview and refusals passed")
    for case, end in [("cancel-final", "Caller resumed, canceled"),
                      ("replace-root-final", "Worktree root changed")]:
        (base / "calls").write_text("")
        (base / "caller-count").write_text("0")
        log = Path(run(case).split("Queued. Log: ")[1].strip())
        for _ in range(100):
            if end in log.read_text():
                break
            time.sleep(.1)
        output = log.read_text()
        assert end in output and "Verified .omx backup" in output, output
        backup = Path(output.split("Closeout backup: ")[1].splitlines()[0])
        assert (base / "calls").read_text() == ""
        assert (base / "caller-count").read_text() == "5"
        if case == "cancel-final":
            assert marker.read_text() == identity and mutex.exists() and lease.is_dir()
        else:
            assert wt.is_symlink() and not any(wt.iterdir())
            assert (backup / marker.name).read_text() == identity
            assert (backup / directory.name / mutex.name).exists()
            wt.unlink()
            (base / "replacement-wt").rmdir()
            (base / "original-wt").rename(wt)
            (backup / directory.name).rename(directory)
            (backup / marker.name).rename(marker)
        log.unlink()
        print(case, "passed")
    for case, end in [("ignored-lock-final", "OMX locks changed"),
                      ("evidence-final", "OMX evidence changed"),
                      ("dirty-final", "Dirty worktree")]:
        excludes = base / ".git/info/exclude"
        original_excludes = excludes.read_text()
        if case == "ignored-lock-final":
            excludes.write_text(original_excludes + ".omx-state-locks/\n.omx-state-locks.identity.json\n")
            assert not json.loads(run("preview"))["move_locks"]
        (base / "calls").write_text("")
        (base / "caller-count").write_text("0")
        log = Path(run(case).split("Queued. Log: ")[1].strip())
        for _ in range(100):
            if end in log.read_text():
                break
            time.sleep(.1)
        output = log.read_text()
        assert end in output and "Verified .omx backup" in output, output
        backup = Path(output.split("Closeout backup: ")[1].splitlines()[0])
        assert (backup / ".omx/verification/proof").read_text() == "passed"
        assert not (base / "calls").read_text()
        assert (base / "caller-count").read_text() == "5"
        assert marker.read_text() == identity and mutex.exists() and lease.is_dir()
        if case == "ignored-lock-final":
            assert (directory / ("b" * 64 + ".mutex")).exists()
            (directory / ("b" * 64 + ".mutex")).unlink()
            (directory / ("b" * 64 + ".lock")).rmdir()
            excludes.write_text(original_excludes)
        elif case == "evidence-final":
            assert (evidence / "proof").read_text() == "alterd"
            (evidence / "proof").write_text("passed")
        else:
            assert (wt / "new-file").exists()
            (wt / "new-file").unlink()
        log.unlink()
        print(case, "passed")
    for case, end in [("failed", "CalledProcessError"), ("remove", "Parent retained")]:
        (base / "calls").write_text("")
        log = Path(run(case).split("Queued. Log: ")[1].strip())
        for _ in range(100):
            if end in log.read_text():
                break
            time.sleep(.1)
        output = log.read_text()
        assert end in output and "Verified .omx backup" in output, output
        backup = Path(output.split("Closeout backup: ")[1].splitlines()[0])
        assert backup.parent == backups and (backup / ".omx/verification/proof").read_text() == "passed"
        assert (backup / ".omx/verification/link").is_symlink()
        assert (base / "calls").read_text() == archive
        if case == "failed":
            assert marker.read_text() == identity and mutex.exists() and lease.is_dir()
        else:
            assert not wt.exists() and (backup / marker.name).read_text() == identity
        log.unlink()
        print(case, "passed")
