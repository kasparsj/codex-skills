"""Close the calling Paseo workspace after the requesting turn ends."""
import argparse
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


def snapshot(wid, pid, last):
    parent = project(pid)
    rows = workspaces()
    target = one(rows, "workspaceId", wid)
    root = Path(target["cwd"]).resolve(strict=True)
    source = Path(parent["path"]).resolve(strict=True)
    require(target["isolation"] == "worktree" and target["project"] == parent["name"]
            and parent["name"] and source != root, "Expected a project worktree")
    require(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root
            and git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
            == git(source, "rev-parse", "--path-format=absolute", "--git-common-dir"),
            "Git checkout mismatch")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"), "Dirty worktree")
    siblings = [r for r in rows if r["workspaceId"] != wid and r["project"] == parent["name"]]
    return dict(workspace=wid, root=str(root), head=git(root, "rev-parse", "HEAD"),
                parent=parent, remove_parent=last and not siblings)


def close(plan, message):
    wid, parent = plan["workspace"], plan["parent"]
    pid = parent["projectId"]
    require(snapshot(wid, pid, plan["remove_parent"]) == plan, "Target or siblings changed")
    agent = caller(wid)
    require(agent["status"] == "idle" and agent["lastUserMessageAt"] == message,
            "Caller resumed, canceled")
    result = paseo("workspace", "archive", wid)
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
