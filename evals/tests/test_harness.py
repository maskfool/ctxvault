import json
import os
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from handoff_eval import arms, report, runner, tasks, vault
from handoff_eval.agents import Run, Step

FAKE = Path(__file__).with_name("fake_agent.py")


class WholeRun(unittest.TestCase):
    """The full experiment with fake agents and the real CtxVault."""

    @classmethod
    def setUpClass(cls):
        if not (vault.DIST / "index.js").exists():
            raise unittest.SkipTest("CtxVault is not built")
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        (root / "bin").mkdir()
        for name in ("claude", "codex"):
            command = root / "bin" / name
            command.write_text(f"#!{sys.executable}\n" + FAKE.read_text().replace("__file__", repr(str(FAKE))))
            command.chmod(0o755)
        for patch in (mock.patch.dict(os.environ, PATH=f"{root / 'bin'}:{os.environ['PATH']}"),
                      mock.patch.object(runner, "RUNS_DIR", root / "runs"),
                      mock.patch("tempfile.gettempdir", return_value=str(root))):
            patch.start()
            cls.addClassCleanup(patch.stop)
        cls.config = runner.Config("t", ["ledger"], "claude", ["claude", "codex"], list(arms.ARMS),
                                   "first_edit", 1, 4000, 100)
        began = time.monotonic()
        runner.execute(cls.config, tasks.load(["ledger"]), say=lambda _: None)
        cls.seconds = time.monotonic() - began
        cls.records = runner.read_records(cls.config.folder)
        cls.handoff = json.loads((cls.config.folder / "ledger-0" / "handoff.json").read_text())

    def test_first_agent_is_cut_off_mid_task(self):
        self.assertLess(self.seconds, 25)
        self.assertEqual(self.handoff["calls"], 2)
        self.assertFalse(self.handoff["already_solved"])
        self.assertGreater(self.handoff["passed"], 0)

    def test_each_arm_holds_what_it_should(self):
        has = {arm: {word for word in ("NOTE-GOAL", "FACT-TITLE", "TRACE-TEXT", "TRACE-RESULT") if word in text}
               for arm, text in self.handoff["arms"].items()}
        self.assertEqual(has, {
            "repo_only": set(),
            "raw_trace": {"TRACE-TEXT", "TRACE-RESULT"},
            "note_only": {"NOTE-GOAL"},
            "ctxvault": {"NOTE-GOAL", "FACT-TITLE", "TRACE-TEXT", "TRACE-RESULT"},
        })

    def test_every_takeover_is_recorded(self):
        self.assertEqual(len(self.records), 8)
        self.assertEqual([r["error"] for r in self.records], [None] * 8)
        for record in self.records:
            self.assertEqual(record["solved"], record["arm"] != "repo_only", record)
            self.assertEqual(record["version"], "fake 1.0")

    def test_both_output_formats_are_measured(self):
        by = {(r["successor"], r["arm"]): r for r in self.records}
        self.assertEqual(by["claude", "ctxvault"]["input_tokens"], 100)
        self.assertEqual(by["codex", "ctxvault"]["input_tokens"], 200)
        for successor in ("claude", "codex"):
            self.assertEqual(by[successor, "ctxvault"]["calls"], 2)
            self.assertEqual(by[successor, "ctxvault"]["calls_before_first_change"], 1)

    def test_a_takeover_stops_at_the_call_limit(self):
        config = replace(self.config, successors=["codex"], arms=["ctxvault"], max_calls=1)
        folder = self.config.folder / "ledger-0"
        record = runner.second_agent(config, tasks.load(["ledger"])[0], 0, "codex", "ctxvault", self.handoff,
                                     folder, Path(self.scratch.name) / "limited")
        self.assertTrue(record["hit_call_limit"])
        self.assertIsNone(record["error"])

    def test_running_again_repeats_nothing(self):
        runner.execute(self.config, tasks.load(["ledger"]), say=lambda _: None)
        self.assertEqual(len(runner.read_records(self.config.folder)), 8)


class Pieces(unittest.TestCase):
    def test_first_test_checkpoint_waits_for_an_edit(self):
        test_run = Step("call", "Bash", '{"command": "python3 -m unittest"}')
        edit = Step("call", "Edit", "{}", changed_files=True)
        self.assertFalse(runner.after_first_test(Run(steps=[test_run])))
        self.assertFalse(runner.after_first_test(Run(steps=[edit])))
        self.assertTrue(runner.after_first_test(Run(steps=[edit, test_run])))

    def test_long_results_are_shortened_in_the_trace(self):
        trace = arms.render_trace(Run(steps=[Step("call", "Read", "{}", "x" * 5000)]))
        self.assertIn("[1000 more characters]", trace)

    def test_report_compares_on_the_same_work(self):
        def record(task, arm, calls, **other):
            return {"task": task, "rep": 0, "successor": "codex", "arm": arm, "calls": calls, "solved": True,
                    "calls_before_first_change": 1, "input_tokens": 10, "seconds": 1, "error": None,
                    "already_solved": False, "hit_call_limit": False} | other
        text = report.render([
            record("a", "repo_only", 10), record("a", "ctxvault", 5),
            record("b", "repo_only", 100), record("b", "ctxvault", 90),
            record("c", "repo_only", 1, already_solved=True), record("d", "ctxvault", 1, error="limit"),
            record("a", "note_only", 100, input_tokens=None, hit_call_limit=True),
        ])
        self.assertIn("| `ctxvault` | 2/2 | 48 (-30%)", text)
        self.assertIn("| `note_only` | 1/1 | 100 (+900%) | 1 (+0%) | unknown |", text)
        self.assertIn("1 run(s) hit the call limit", text)
        self.assertIn("Pilot only", text)
        self.assertIn("1 run(s) whose task was already solved", text)
        self.assertIn("1 run(s) that ended in an error", text)


if __name__ == "__main__":
    unittest.main()
