"""Run against a disposable Git worktree and a fake Paseo executable."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

skill = Path(__file__).resolve().parents[2] / "skills/paseo-closeout/scripts/closeout.py"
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
    data = [dict(id="a",workspaceId="w",status="idle",lastUserMessageAt="now")]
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
    directory.mkdir()
    marker = wt / ".omx-state-locks.identity.json"
    info = directory.stat()
    identity = json.dumps(dict(dev=info.st_dev, ino=info.st_ino), separators=(",", ":")) + "\n"
    marker.write_text(identity)
    mutex = directory / ("a" * 64 + ".mutex")
    mutex.touch()
    lease = mutex.with_suffix(".lock")
    lease.mkdir()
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
    mutex.touch()
    (wt / "other").touch()
    run("mixed", "Dirty worktree")
    (wt / "other").unlink()
    assert not backups.exists() and not (base / "calls").read_text()
    print("OMX preview and refusals passed")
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
