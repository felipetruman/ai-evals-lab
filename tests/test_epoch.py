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
            ({"held_back_scenarios": [*self.evidence["held_back_scenarios"], "other"]},
             "held_back_count_differs_from_plan"),
            ({"protected_checked": ["identity-verified"]}, "protected_ids_differ_from_plan"),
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

    def test_review_compares_settings_recorded_at_launch(self):
        for field, actual in (
            ("may_change", ["code"]),
            ("max_cost_per_conversation_usd", 10),
            ("max_cost_increase_pct", 25),
            ("max_latency_increase_pct", 25),
            ("credits", 200),
            ("minutes", 60),
            ("models", ["other"]),
            ("locked_files", []),
        ):
            with self.subTest(field=field):
                settings = {**self.evidence["launched_settings"], field: actual}
                report = review_epoch(self.plan, {**self.evidence, "launched_settings": settings})
                self.assertFalse(report["eligible_for_human_review"])
                self.assertIn("launch_settings_differ_from_plan", report["blockers"])
        with self.assertRaises(ValueError):
            review_epoch(self.plan, {**self.evidence, "launched_settings": {}})

    def test_equal_counts_do_not_substitute_protected_or_locked_cases(self):
        plan_targets = self.evidence["target_scenarios"]
        plan_holdout = self.evidence["held_back_scenarios"]
        report = review_epoch(self.plan, {
            **self.evidence,
            "target_scenarios": plan_targets[4:] + plan_holdout,
            "held_back_scenarios": plan_targets[:4],
            "protected_checked": ["unrelated-a", "unrelated-b"],
        })
        self.assertFalse(report["eligible_for_human_review"])
        self.assertIn("held_back_ids_differ_from_locked_split", report["blockers"])
        self.assertIn("protected_ids_differ_from_plan", report["blockers"])

    def test_variations_stay_with_their_original_scenarios(self):
        plan = EpochPlan.read({
            **self.raw_plan,
            "failing": ["train-a", "train-b", "test-a", "test-b", "test-c", "test-d"],
            "locked_test_cases": ["test-a", "test-b", "test-c", "test-d"],
        })
        evidence = {
            **self.evidence,
            "plan_sha256": plan.digest,
            "target_scenarios": ["train-a", "train-b", "train-a-var"],
            "held_back_scenarios": ["test-a", "test-b", "test-c", "test-d", "test-a-var"],
            "variation_parents": {"train-a-var": "train-a", "test-a-var": "test-a"},
        }
        self.assertTrue(review_epoch(plan, evidence)["eligible_for_human_review"])
        for locked in (plan.locked_test_cases, None):
            with self.subTest(locked=locked):
                varied_plan = EpochPlan.read({
                    **self.raw_plan, "failing": list(plan.failing),
                    "locked_test_cases": list(locked) if locked else None,
                })
                report = review_epoch(varied_plan, {
                    **evidence,
                    "plan_sha256": varied_plan.digest,
                    "target_scenarios": ["train-a", "train-b", "test-a-var"],
                    "held_back_scenarios": ["test-a", "test-b", "test-c", "test-d", "train-a-var"],
                })
                self.assertFalse(report["eligible_for_human_review"])
                self.assertIn("target_and_holdout_overlap", report["blockers"])

    def test_cli_keeps_input_files_when_output_aliases_them(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = Path(directory) / "plan.json"
            evidence = Path(directory) / "evidence.json"
            plan.write_bytes(PLAN_PATH.read_bytes())
            evidence.write_bytes(EVIDENCE_PATH.read_bytes())
            link = Path(directory) / "linked.json"
            link.symlink_to(plan)
            hardlink = Path(directory) / "hardlinked.json"
            hardlink.hardlink_to(evidence)
            command = [sys.executable, "-m", "evals_lab.epoch_cli"]
            for mode, arguments, output in (
                ("plan", [], plan),
                ("plan", [], link),
                ("review", ["--evidence", str(evidence)], evidence),
                ("review", ["--evidence", str(evidence)], hardlink),
            ):
                with self.subTest(output=output):
                    result = subprocess.run(
                        command + [mode, "--plan", str(plan), *arguments, "--output", str(output)],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("--output must use a different file", result.stderr)
                    self.assertEqual(plan.read_bytes(), PLAN_PATH.read_bytes())
                    self.assertEqual(evidence.read_bytes(), EVIDENCE_PATH.read_bytes())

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
