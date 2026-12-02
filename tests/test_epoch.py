import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evals_lab.epoch import EpochPlan, review_epoch

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "examples/epoch-plan.json"
EVIDENCE_PATH = ROOT / "examples/epoch-evidence.json"


class EpochTests(unittest.TestCase):
    def setUp(self):
        self.raw_plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
        self.plan = EpochPlan.read(self.raw_plan)
        self.evidence = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))

    def test_locked_split_and_synthetic_evidence_pass(self):
        report = self.plan.preflight()
        self.assertTrue(report["eligible"])
        self.assertTrue(report["locked_split"])
        self.assertEqual(report["initial_held_back_count"], 4)
        self.assertEqual(report["may_change"], ["instructions"])
        self.assertTrue(review_epoch(self.plan, self.evidence)["eligible_for_human_review"])

    def test_small_unlocked_run_requires_variations(self):
        plan = EpochPlan.read({
            **self.raw_plan, "locked_test_cases": None, "failing": ["a", "b", "c"],
        })
        report = plan.preflight()
        self.assertTrue(report["eligible"])
        self.assertTrue(report["variations_required"])
        self.assertTrue(report["limited_validation_expected"])
        self.assertIsNone(report["initial_held_back_count"])

    def test_unsafe_plans_are_blocked(self):
        cases = (
            ({"source": "hosted", "commit_sha": None}, "hosted_source"),
            ({"diagnosed": False}, "run_not_finished_and_diagnosed"),
            ({"failing": ["a", "b"]}, "fewer_than_three_failures"),
            ({"failing": ["a", "b", "c"], "unsaved_changes": True},
             "save_environment_before_variations"),
            ({"failing": self.raw_plan["locked_test_cases"]}, "no_target_in_train_split"),
            ({"protected": ["refund-09"]}, "protected_case_in_test_split"),
            ({"protected": []}, "no_protected_cases"),
        )
        for update, blocker in cases:
            with self.subTest(blocker=blocker):
                report = EpochPlan.read({**self.raw_plan, **update}).preflight()
                self.assertFalse(report["eligible"])
                self.assertIn(blocker, report["blockers"])

    def test_invalid_plan_types_and_baseline_model(self):
        for update in ({"credits": True}, {"models": ["other"]}, {"failing": ["a", "a"]}):
            with self.subTest(update=update):
                with self.assertRaises(ValueError):
                    EpochPlan.read({**self.raw_plan, **update})

    def test_insufficient_or_mismatched_evidence_blocks_review(self):
        cases = (
            ({"validation": "limited"}, "insufficient_held_back_validation"),
            ({"held_back_scenarios": 5}, "held_back_count_differs_from_plan"),
            ({"protected_checked": 1}, "protected_coverage_differs_from_plan"),
            ({"protected_regressions": 1}, "protected_regressions"),
            ({"credits_spent": 101}, "credits_limit_exceeded"),
            ({"elapsed_seconds": 1801}, "time_limit_exceeded"),
            ({"run_id": "different"}, "mismatched_run_id"),
            ({"plan_sha256": "different"}, "mismatched_plan_sha256"),
            ({"status": "stopped_at_budget"}, "epoch_not_ready_for_review"),
            ({"checks": {}}, "check_change_valid_not_passed"),
            ({"checks": {**self.evidence["checks"], "approved_models": "unknown"}},
             "check_approved_models_not_passed"),
        )
        for update, blocker in cases:
            with self.subTest(blocker=blocker):
                review = review_epoch(self.plan, {**self.evidence, **update})
                self.assertFalse(review["eligible_for_human_review"])
                self.assertIn(blocker, review["blockers"])

    def test_cli_exit_codes_and_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            report = Path(directory) / "reports" / "epoch.json"
            command = [sys.executable, "-m", "evals_lab.epoch_cli", "review",
                       "--plan", str(PLAN_PATH), "--evidence", str(path),
                       "--output", str(report)]
            for expected, payload in (
                (0, json.dumps(self.evidence)),
                (2, json.dumps({**self.evidence, "status": "stopped"})),
                (1, "{"),
            ):
                with self.subTest(exit_code=expected):
                    path.write_text(payload, encoding="utf-8")
                    result = subprocess.run(command, capture_output=True, text=True)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    if expected != 1:
                        self.assertEqual(json.loads(report.read_text()), json.loads(result.stdout))
