"""Run against a disposable Git worktree and a fake Paseo executable."""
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
import json, os, sys
from pathlib import Path
base = Path(__file__).parent
mode = os.environ["CASE"]
log = base / "calls"
calls = log.read_text()
cmd = " ".join(sys.argv[1:-1])
if cmd == "project ls":
    data = [] if "delete" in calls else [dict(projectId="p",name="repo",path=str(base))]
elif cmd == "workspace ls --background":
    data = [] if "archive" in calls else [dict(workspaceId="w",project="repo",cwd=str(base/"wt"),isolation="worktree")]
    if mode == "hidden" or (mode == "late" and "archive" in calls):
        data.append(dict(workspaceId="other",project="repo",background=True))
elif cmd == "ls --global --background":
    data = [dict(id="a",workspaceId="w",status="idle",lastUserMessageAt="now")]
elif cmd in ("workspace archive w","project delete p"):
    log.write_text(calls + cmd + "\\n")
    if mode == "blocked":
        sys.exit(1)
    data = dict(workspaceId="w",status="archived",archivedAt="now")
else:
    raise ValueError(cmd)
print(json.dumps(data))
""")
    fake.chmod(0o700)
    env = dict(os.environ, PATH=f"{base}:{os.environ['PATH']}", PASEO_HOST="",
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
