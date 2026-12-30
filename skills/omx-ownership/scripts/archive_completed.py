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
    require(end["event"] == "aggregate_completed"
            and sum(e["event"] == "aggregate_completed" for e in events) == 1
            and end["status"] == done["status"] == "complete"
            and end["ts"] == done["completedAt"] == plan["updatedAt"]
            and end["evidence"] == done["evidence"] and done["evidence"], "completion mismatch")
    goal = done["codexGoal"]
    raw = goal["raw"]
    require(isinstance(raw, dict), "missing native snapshot")
    if "goal" in raw:
        require(not {"status", "threadId", "objective"}.intersection(raw), "ambiguous native snapshot")
        raw = raw["goal"]
    require(isinstance(raw, dict) and goal == end["codexGoal"] and goal["available"] is True
            and goal["status"] == raw["status"] == "complete"
            and isinstance(raw["threadId"], str) and raw["threadId"].strip()
            and raw.get("objective", goal["objective"]) == goal["objective"] == plan["codexObjective"],
            "missing or conflicting native goal")
    goals = {g["id"]: g for g in plan["goals"]}
    require(goals and len(goals) == len(plan["goals"]), "missing or duplicate goals")
    require(end["goalId"] in goals, "unknown final goal")
    require(plan.get("activeGoalId") is None, "active goal")
    completions = {}
    blocks = {}
    failures = {}
    for i, event in enumerate(events):
        kind = event["event"]
        if not isinstance(kind, str):
            raise ValueError("invalid ledger event")
        if not kind.startswith("goal_") and kind != "final_review_failed":
            continue
        key = event["goalId"]
        require(key in goals and key not in completions, "unknown or already completed goal")
        if kind == "final_review_failed":
            require(key not in failures and key not in blocks, "duplicate or late review failure")
            failures[key] = i
        elif kind == "goal_completed":
            completions[key] = (i, event)
        elif kind == "goal_review_blocked":
            require(key not in blocks, "duplicate review block")
            # The writer appends failure, resolver creation and block together.
            require(failures.pop(key, None) == i - 2, "missing or misplaced review failure")
            failure, added = events[i - 2:i]
            require(all(failure.get(k) == event.get(k)
                        for k in ("ts", "status", "evidence", "codexGoal")),
                    "conflicting review failure")
            require(added["event"] == "goal_added" and added.get("status") == "pending"
                    and added.get("ts") == event["ts"] and added.get("evidence") == event["evidence"]
                    and goals[added["goalId"]].get("resolvesReviewBlockedGoalId") == key,
                    "unverified resolver creation")
            blocks[key] = (i, event)
    require(not failures, "unresolved final review failure")
    require(completions.keys() == goals.keys(), "unfinished or unverified goal")
    for g in plan["goals"]:
        require(g["status"] == "complete", "unfinished or unverified goal")
        if "resolvesReviewBlockedGoalId" in g:
            parent = goals.get(g["resolvesReviewBlockedGoalId"])
            require(parent and isinstance(parent.get("reviewBlockerResolution"), dict)
                    and parent["reviewBlockerResolution"].get("resolverGoalId") == g["id"],
                    "unmatched review resolver")
        evidence = g["evidence"]
        if g["id"] in blocks or "reviewBlockerResolution" in g or "reviewBlockedAt" in g:
            # OMX preserves the failed review on the parent and records the
            # successful checkpoint on both the resolution and its resolver.
            resolution = g.get("reviewBlockerResolution")
            require(isinstance(resolution, dict), "missing review resolution")
            resolver = goals.get(resolution.get("resolverGoalId"))
            require(resolver and resolver is not g
                    and resolver.get("resolvesReviewBlockedGoalId") == g["id"]
                    and resolution["status"] == resolver["status"] == "complete"
                    and resolution["resolvedAt"] == resolver["completedAt"] == g["completedAt"]
                    and resolution["evidence"] == resolver["evidence"] and resolution["evidence"],
                    "unverified review resolution")
            require(g["id"] in blocks, "missing original review")
            index, block = blocks[g["id"]]
            require(index < min(completions[g["id"]][0], completions[resolver["id"]][0])
                    and block["ts"] == g["reviewBlockedAt"] and block["status"] == "review_blocked"
                    and block["evidence"] == evidence, "unverified original review")
            evidence = resolution["evidence"]
        _, completed = completions[g["id"]]
        require(completed["ts"] == g["completedAt"] and completed["status"] == "complete"
                and completed["evidence"] == evidence, "unfinished or unverified goal")

    # OMX writes the resolver checkpoint, then its resolved parent (if any),
    # then the aggregate receipt naming the resolver.
    final = goals[end["goalId"]]
    require("reviewBlockerResolution" not in final, "aggregate names resolved parent")
    terminal = [final["id"]]
    if "resolvesReviewBlockedGoalId" in final:
        terminal.append(final["resolvesReviewBlockedGoalId"])
    if "qualityGate" in end or "resolvesReviewBlockedGoalId" in final:
        gate = end.get("qualityGate")
        verification = gate.get("verification") if isinstance(gate, dict) else None
        require(isinstance(verification, dict) and verification.get("status") == "passed"
                and isinstance(verification.get("commands"), list) and verification["commands"]
                and isinstance(verification.get("evidence"), str) and verification["evidence"].strip(),
                "missing or failed verification")
    for offset, key in enumerate(reversed(terminal), start=2):
        index, checkpoint = completions[key]
        require(index == len(events) - offset
                and checkpoint["ts"] == end["ts"] and checkpoint["evidence"] == end["evidence"]
                and checkpoint.get("codexGoal") == goal
                and checkpoint.get("qualityGate") == end.get("qualityGate"),
                "aggregate does not match final checkpoint")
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
