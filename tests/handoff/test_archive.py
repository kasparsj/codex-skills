import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

script = Path(__file__).resolve().parents[2] / "skills/handoff/scripts/archive_completed.py"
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
        (mod.RUN / "brief.md").write_text("task")
        (mod.RUN / "goals.json").write_text(json.dumps(plan))
        (mod.RUN / "ledger.jsonl").write_text("\n".join(map(json.dumps, events)))
        self.data = mod.snapshot(mod.RUN)
        self.digest = mod.check(self.data)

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
