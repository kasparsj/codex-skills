import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

script = Path(__file__).resolve().parents[2] / "skills/omx-ownership/scripts/archive_completed.py"
spec = importlib.util.spec_from_file_location("archive_completed", script)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        mod.RUN.mkdir(parents=True)
        native = dict(status="complete", available=True, objective="task",
                      raw=dict(threadId="previous", status="complete"))
        goal = dict(id="G1", status="complete", completedAt="end", evidence="passed")
        done = dict(status="complete", completedAt="end", evidence="passed", codexGoal=native)
        plan = dict(version=1, codexGoalMode="aggregate", codexObjective="task", goals=[goal],
                    aggregateCompletion=done, createdAt="start", updatedAt="end",
                    briefPath=str(mod.RUN / "brief.md"), goalsPath=str(mod.RUN / "goals.json"),
                    ledgerPath=str(mod.RUN / "ledger.jsonl"))
        events = [dict(event="plan_created", ts="start"),
                  dict(event="goal_completed", goalId="G1", ts="end", **done),
                  dict(event="aggregate_completed", goalId="G1", ts="end", **done)]
        self.plan, self.events = plan, events
        self.data = self.write_run()
        self.digest = mod.check(self.data)

    def write_run(self):
        plan, events = self.plan, self.events
        (mod.RUN / "brief.md").write_text("task")
        (mod.RUN / "goals.json").write_text(json.dumps(plan))
        (mod.RUN / "ledger.jsonl").write_text("\n".join(map(json.dumps, events)))
        return mod.snapshot(mod.RUN)

    def test_native_snapshot(self):
        native = self.plan["aggregateCompletion"]["codexGoal"]
        goal = dict(native["raw"], objective="task")
        native["raw"] = {"goal": goal, "remainingTokens": None}
        data = self.write_run()
        digest = mod.check(data)
        self.assertNotEqual(digest, self.digest)
        with patch.object(mod, "binding", return_value="verified"):
            with self.assertRaisesRegex(ValueError, "run changed"):
                mod.archive(self.digest)
            self.assertEqual(mod.snapshot(mod.RUN), data)
            mod.archive(digest)
        archive, = mod.RUN.parent.glob("ultragoal-complete-*")
        self.assertEqual(mod.snapshot(archive), data)

    def test_conflicting_snapshots(self):
        native = self.plan["aggregateCompletion"]["codexGoal"]
        goal = native["raw"]
        for raw in [dict(goal=None), dict(goal=goal, status="complete"),
                    dict(goal=dict(goal, status="active")), dict(goal=dict(goal, threadId="")),
                    dict(goal=dict(goal, objective="other")), dict(goal, objective="other")]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                native["raw"] = raw
                mod.check(self.write_run())
        native["raw"] = dict(goal=goal)
        self.events[-1]["codexGoal"] = dict(native, raw=goal)
        with self.assertRaises(ValueError):
            mod.check(self.write_run())

    def test_optional_ordinary_gate(self):
        verification = dict(status="passed", commands=["test"], evidence="verified")
        for event in self.events[-2:]:
            event["qualityGate"] = dict(verification=verification)
        self.assertEqual(len(mod.check(self.write_run())), 64)
        with patch.dict(verification, status="failed"):
            self.assert_archive_blocked()

    def test_resolved_review(self):
        fix = self.plan["goals"][0]
        fix["resolvesReviewBlockedGoalId"] = "review"
        resolution = dict(resolverGoalId="G1", status="complete", resolvedAt="end", evidence="passed")
        parent = dict(id="review", status="complete", completedAt="end", evidence="failed",
                      reviewBlockedAt="blocked", reviewBlockerResolution=resolution)
        self.plan["goals"].append(parent)
        blocked = dict(event="goal_review_blocked", goalId="review", ts="blocked",
                       status="review_blocked", evidence="failed")
        failure = dict(blocked, event="final_review_failed")
        added = dict(event="goal_added", goalId="G1", ts="blocked", status="pending", evidence="failed")
        completed = dict(self.events[1], goalId="review")
        self.events[1:1] = [failure, added, blocked]
        self.events.insert(-1, completed)
        self.assert_archive_blocked()
        verification = dict(status="passed", commands=["test"], evidence="verified")
        for event in self.events[-3:]:
            event["qualityGate"] = dict(verification=verification)
        with patch.dict(verification, status="failed"):
            self.assert_archive_blocked()
        self.assertEqual(len(mod.check(self.write_run())), 64)
        for record, key, wrong in [
            (parent, "evidence", "passed"), (parent, "reviewBlockerResolution", None),
            (resolution, "resolverGoalId", "unknown"), (resolution, "status", "pending"),
            (resolution, "resolvedAt", "later"), (resolution, "evidence", "failed"),
            (fix, "resolvesReviewBlockedGoalId", "other"), (fix, "status", "blocked"),
            (fix, "evidence", "different"), (blocked, "event", "goal_started"),
            (self.events[-3], "evidence", "different"), (completed, "evidence", "failed"),
        ]:
            with self.subTest(key=key, wrong=wrong), patch.dict(record, {key: wrong}):
                with self.assertRaises(ValueError):
                    mod.check(self.write_run())

        for missing in ([failure], [added], [failure, added]):
            with self.subTest(missing=missing), patch.object(
                    self, "events", [e for e in self.events if e not in missing]):
                self.assert_archive_blocked()
        for field, value in [("goalId", "review"), ("status", "complete"),
                             ("ts", "later"), ("evidence", "different")]:
            with self.subTest(field=field), patch.dict(added, {field: value}):
                self.assert_archive_blocked()
        with patch.dict(self.events[-1], goalId="review"):
            self.assert_archive_blocked()
        with patch.dict(self.events[1], evidence="different"):
            self.assert_archive_blocked()
        self.events.insert(-1, dict(blocked, ts="end", evidence="failed again"))
        self.assert_archive_blocked()
        self.events.pop(-2)
        self.events.remove(blocked)
        self.events.insert(-2, blocked)
        self.assert_archive_blocked()

    def test_duplicate_aggregate(self):
        self.events.insert(1, dict(self.events[-1], status="failed"))
        self.assert_archive_blocked()

    def test_unresolved_final_review(self):
        self.events.insert(1, dict(event="final_review_failed", goalId="G1", ts="middle",
                                   status="review_blocked", evidence="failed"))
        self.assert_archive_blocked()

    def test_wrong_aggregate_goal(self):
        # Even identical timestamps and evidence cannot make an earlier goal final.
        self.plan["goals"].insert(0, dict(self.plan["goals"][0], id="G0"))
        self.events.insert(1, dict(self.events[1], goalId="G0"))
        self.events[-1]["goalId"] = "G0"
        self.assert_archive_blocked()

    def test_missing_final_snapshot(self):
        del self.events[-2]["codexGoal"]
        self.assert_archive_blocked()

    def test_conflicting_final_checkpoint(self):
        final = self.events[-2]
        for field, value in [("codexGoal", dict(final["codexGoal"], status="active")),
                             ("qualityGate", {"status": "failed"})]:
            with self.subTest(field=field), patch.dict(final, {field: value}):
                self.assert_archive_blocked()

    def test_conflicting_completion(self):
        self.events.insert(-1, dict(self.events[1], evidence="different"))
        self.assert_archive_blocked()

    def test_lifecycle_after_completion(self):
        for kind, goal in [("goal_started", "G1"), ("goal_failed", "G1"),
                           ("final_review_failed", "G1"), ("goal_started", "unknown")]:
            with self.subTest(event=kind, goal=goal):
                self.events.insert(-1, dict(event=kind, goalId=goal, ts="end"))
                try:
                    self.assert_archive_blocked()
                finally:
                    self.events.pop(-2)

    def test_retry_before_completion(self):
        self.events[1:1] = [dict(event=kind, goalId="G1", ts="middle")
                            for kind in ("goal_failed", "goal_retried", "goal_started")]
        self.assertEqual(len(mod.check(self.write_run())), 64)

    def test_active_goal(self):
        self.plan["activeGoalId"] = "G1"
        self.assert_archive_blocked()

    def assert_archive_blocked(self):
        before = self.write_run()
        with self.assertRaises(ValueError) as refusal:
            mod.check(before)
        with patch.object(mod, "binding", return_value="verified"), self.assertRaises(ValueError) as error:
            mod.archive(self.digest)
        self.assertEqual(str(error.exception), str(refusal.exception))
        self.assertEqual(mod.snapshot(mod.RUN), before)
        self.assertEqual(list(mod.RUN.parent.iterdir()), [mod.RUN])

    def test_completed_checkpoints_without_aggregate(self):
        # Fresh and next must isolate this run, even with a complete native goal.
        del self.plan["aggregateCompletion"]
        self.events.pop()
        before = self.write_run()
        result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("aggregateCompletion", result.stderr)
        self.assertEqual(mod.snapshot(mod.RUN), before)
        self.assertEqual(list(mod.RUN.parent.iterdir()), [mod.RUN])

    def test_sender_preflight_is_read_only(self):
        command = [sys.executable, str(script)]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), self.digest)
        self.assertEqual(mod.snapshot(mod.RUN), self.data)

        path = mod.RUN / "goals.json"
        plan = json.loads(path.read_bytes())
        plan["goals"] += [dict(id="G005", status="review_blocked"),
                          dict(id="G006", status="review_blocked"),
                          dict(id="G007", status="in_progress")]
        path.write_text(json.dumps(plan))
        before = mod.snapshot(mod.RUN)
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Blocked: unfinished or unverified goal", result.stderr)
        self.assertEqual(mod.snapshot(mod.RUN), before)
        self.assertEqual(list(mod.RUN.parent.iterdir()), [mod.RUN])

    def test_completed(self):
        with patch.object(mod, "binding", return_value="verified"):
            mod.archive(self.digest)
        self.assertEqual(list(mod.RUN.iterdir()), [])
        archive, = mod.RUN.parent.glob("ultragoal-complete-*")
        self.assertEqual(mod.snapshot(archive), self.data)

    def test_conflicts(self):
        with patch.object(mod, "binding", return_value="verified"):
            mod.LOCK.touch()
            with self.assertRaises(FileExistsError):
                mod.archive(self.digest)
            mod.LOCK.unlink()
            with self.assertRaises(ValueError):
                mod.archive("changed")
        self.assertEqual(mod.snapshot(mod.RUN), self.data)

    def test_owner(self):
        with patch.dict(os.environ, {"CODEX_THREAD_ID": "missing"}):
            with self.assertRaises(FileNotFoundError):
                mod.archive(self.digest)
        with patch.object(mod, "binding", side_effect=["old", "new"]):
            with self.assertRaises(ValueError):
                mod.archive(self.digest)
        self.assertEqual(mod.snapshot(mod.RUN), self.data)

    def test_incomplete(self):
        for filename, old, new in [("goals.json", b'"complete"', b'"in_progress"'),
                                   ("ledger.jsonl", b"aggregate_completed", b"goal_started")]:
            with self.assertRaises(ValueError):
                mod.check({**self.data, filename: self.data[filename].replace(old, new)})
        (mod.RUN / "brief.md").unlink()
        with self.assertRaises(ValueError):
            mod.snapshot(mod.RUN)
