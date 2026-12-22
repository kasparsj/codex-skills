"""Check an aggregate run, or archive it after the leader verifies exclusive ownership."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

RUN = Path(".omx/ultragoal")
FILES = ("brief.md", "goals.json", "ledger.jsonl")
LOCK = RUN / ".mutation.lock"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def snapshot(directory, locked=False):
    names = set(FILES) | ({LOCK.name} if locked else set())
    require(not directory.is_symlink() and {p.name for p in directory.iterdir()} == names,
            "unexpected, missing or locked artifacts")
    data = {}
    for name in FILES:
        path = directory / name
        require(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1, name)
        data[name] = path.read_bytes()
        require(data[name].strip(), name)
    return data


def check(data):
    plan = json.loads(data["goals.json"])
    events = [json.loads(line) for line in data["ledger.jsonl"].splitlines()]
    require(plan["version"] == 1 and plan["codexGoalMode"] == "aggregate", "unsupported plan")
    for key, name in zip(("briefPath", "goalsPath", "ledgerPath"), FILES):
        require(plan[key] == str(RUN / name), "unexpected artifact path")
    require(events[0]["event"] == "plan_created" and events[0]["ts"] == plan["createdAt"]
            and sum(e["event"] == "plan_created" for e in events) == 1, "mixed ledger")
    done = plan["aggregateCompletion"]
    end = events[-1]
    require(end["event"] == "aggregate_completed" and end["status"] == done["status"] == "complete"
            and end["ts"] == done["completedAt"] == plan["updatedAt"]
            and end["evidence"] == done["evidence"] and done["evidence"], "completion mismatch")
    goal = done["codexGoal"]
    require(goal == end["codexGoal"] and goal["available"] is True
            and goal["status"] == goal["raw"]["status"] == "complete"
            and goal["raw"]["threadId"] and goal["objective"] == plan["codexObjective"],
            "missing or conflicting native goal")
    require(plan["goals"] and len({g["id"] for g in plan["goals"]}) == len(plan["goals"]),
            "missing or duplicate goals")
    require(end["goalId"] in {g["id"] for g in plan["goals"]}, "unknown final goal")
    for g in plan["goals"]:
        require(g["status"] == "complete" and any(
            e["event"] == "goal_completed" and e["goalId"] == g["id"]
            and e["ts"] == g["completedAt"] and e["status"] == "complete"
            and e["evidence"] == g["evidence"] for e in events),
            "unfinished or unverified goal")
    return hashlib.sha256(b"".join(hashlib.sha256(data[f]).digest() for f in FILES)).hexdigest()


def binding():
    thread = os.environ["CODEX_THREAD_ID"]
    state = RUN.parent / "state"
    require(thread and Path(thread).name == thread and thread != ".." and not state.is_symlink(),
            "invalid thread or state path")
    scope = state / "sessions" / thread
    for path in (state / "session.json", scope / "session-owner.json"):
        require(path.resolve() == Path.cwd() / path, "redirected binding")
    pointer = json.loads((state / "session.json").read_bytes())
    owner = json.loads((scope / "session-owner.json").read_bytes())
    require(Path(pointer["state_root"]).resolve() == state.resolve()
            and Path(owner["state_root"]).resolve() == scope.resolve(), "foreign state root")
    for item in (pointer, owner):
        require(item["native_session_id"] == thread and Path(item["cwd"]).resolve() == Path.cwd()
                and item["session_id"] == thread and item["pid"] == pointer["pid"] > 0
                and item["process_identity"] == pointer["process_identity"], "owner mismatch")
    os.kill(pointer["pid"], 0)
    return pointer, owner


def archive(expected):
    authority = binding()
    with LOCK.open("xb") as lock:
        try:
            data = snapshot(RUN, locked=True)
            require(check(data) == expected, "run changed since preflight")
            dest = Path(tempfile.mkdtemp(prefix="ultragoal-complete-", dir=RUN.parent))
            print(dest.resolve(), flush=True)
            for name, content in data.items():
                with (dest / name).open("xb") as out:
                    out.write(content)
                    out.flush()
                    os.fsync(out.fileno())
            require(snapshot(dest) == data == snapshot(RUN, locked=True)
                    and authority == binding() and os.path.samestat(LOCK.stat(), os.fstat(lock.fileno())),
                    "archive, source or owner changed")
            for name in FILES:
                (RUN / name).unlink()
        finally:
            if os.path.samestat(LOCK.stat(), os.fstat(lock.fileno())):
                LOCK.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", metavar="PREFLIGHT_DIGEST")
    args = parser.parse_args()
    try:
        require(not RUN.parent.is_symlink() and not RUN.is_symlink(), "linked workflow directory")
        if args.archive is None:
            print(check(snapshot(RUN)))
        else:
            archive(args.archive)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        raise SystemExit(f"Blocked: {error}")
