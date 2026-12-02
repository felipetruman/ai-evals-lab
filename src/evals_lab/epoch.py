"""Offline preflight and evidence gate for a Future AGI Environment Epoch."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from math import isfinite

CHECKS = (
    "change_valid", "target_gain", "held_back_gain", "must_pass",
    "holds_over_repeats", "reply_time_and_cost", "approved_models",
)


def _object(value: object, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be an object")
    return value


def _id(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{field} must be a nonempty string without surrounding whitespace")
    return value


def _ids(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be an array")
    items = tuple(_id(item, field) for item in value)
    if len(set(items)) != len(items):
        raise ValueError(f"{field} contains duplicates")
    return items


def _int(value: object, field: str, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return value


def _number(value: object, field: str) -> float | int:
    if type(value) not in (int, float) or value < 0 or (
        isinstance(value, float) and not isfinite(value)
    ):
        raise ValueError(f"{field} must be a finite number >= 0")
    return value


@dataclass(frozen=True)
class EpochPlan:
    environment_id: str
    run_id: str
    environment_version: str
    agent_version: str
    source: str
    commit_sha: str | None
    locked_test_cases: tuple[str, ...] | None
    failing: tuple[str, ...]
    protected: tuple[str, ...]
    credits: int
    minutes: int
    models: tuple[str, ...]
    observed_models: tuple[str, ...]
    locked_files: tuple[str, ...]
    max_latency_increase_pct: int
    max_cost_increase_pct: int
    max_cost_per_conversation_usd: float | int
    finished: bool
    diagnosed: bool
    unsaved_changes: bool

    @classmethod
    def read(cls, raw: object) -> EpochPlan:
        data = _object(raw, "plan")
        if _int(data.get("schema_version"), "schema_version") != 1:
            raise ValueError("unsupported plan schema_version")
        source = data.get("source")
        if source not in ("github", "code_upload", "hosted"):
            raise ValueError("source must be github, code_upload or hosted")
        commit = data.get("commit_sha")
        if source == "github" and (
            not isinstance(commit, str) or len(commit) != 40
            or any(char not in "0123456789abcdef" for char in commit)
        ):
            raise ValueError("GitHub source requires a full lowercase commit SHA")
        if source != "github" and commit is not None:
            raise ValueError("commit_sha is only supported for GitHub source")
        flags = {}
        for field in ("finished", "diagnosed", "unsaved_changes"):
            flags[field] = data.get(field)
            if type(flags[field]) is not bool:
                raise ValueError(f"{field} must be a boolean")
        ids = {field: _id(data.get(field), field) for field in (
            "environment_id", "run_id", "environment_version", "agent_version",
        )}
        lists = {field: _ids(data.get(field), field) for field in (
            "failing", "protected", "models", "locked_files",
        )}
        observed_models = _ids(data.get("observed_models"), "observed_models")
        if not observed_models or not set(observed_models).issubset(lists["models"]):
            raise ValueError("models must include every observed baseline model")
        test_cases = data.get("locked_test_cases")
        latency = _int(data.get("max_latency_increase_pct"), "max_latency_increase_pct")
        cost = _int(data.get("max_cost_increase_pct"), "max_cost_increase_pct")
        if max(latency, cost) > 100:
            raise ValueError("cost and latency increases must be in 0..100 percent")
        return cls(
            **ids, **lists, **flags, source=source, commit_sha=commit,
            observed_models=observed_models,
            locked_test_cases=None if test_cases is None else _ids(test_cases, "locked_test_cases"),
            credits=_int(data.get("credits"), "credits", 1),
            minutes=_int(data.get("minutes"), "minutes", 1),
            max_latency_increase_pct=latency, max_cost_increase_pct=cost,
            max_cost_per_conversation_usd=_number(
                data.get("max_cost_per_conversation_usd"), "max_cost_per_conversation_usd",
            ),
        )

    @property
    def digest(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()

    def preflight(self) -> dict:
        failing = set(self.failing)
        protected = set(self.protected)
        locked = self.locked_test_cases is not None
        test = set(self.locked_test_cases or ())
        variations = len(failing) < 12
        held_back = len(failing & test) if locked else (
            None if variations else len(failing) // 3
        )
        blockers = []
        if self.source == "hosted":
            blockers.append("hosted_source")
        if not self.finished or not self.diagnosed:
            blockers.append("run_not_finished_and_diagnosed")
        if len(failing) < 3:
            blockers.append("fewer_than_three_failures")
        if variations and self.unsaved_changes:
            blockers.append("save_environment_before_variations")
        if failing & protected:
            blockers.append("overlapping_failing_and_protected_cases")
        if protected & test:
            blockers.append("protected_case_in_test_split")
        if locked and not failing - test:
            blockers.append("no_target_in_train_split")
        # The Lab requires regression evidence even if the provider can launch without it.
        if not protected:
            blockers.append("no_protected_cases")
        return {
            "schema_version": 1,
            "eligible": not blockers,
            "blockers": blockers,
            "plan_sha256": self.digest,
            "source": self.source,
            "environment_id": self.environment_id,
            "run_id": self.run_id,
            "commit_sha": self.commit_sha,
            "agent_version": self.agent_version,
            "environment_version": self.environment_version,
            "may_change": ["instructions"],
            "selected_failing_count": len(failing),
            "protected_count": len(protected),
            "locked_split": locked,
            "initial_held_back_count": held_back,
            "variations_required": variations,
            "limited_validation_expected": (
                len(failing) < 6 or (held_back is not None and held_back < 4)
            ),
            "limits": {
                "credits": self.credits,
                "minutes": self.minutes,
                "models": list(self.models),
                "locked_files": list(self.locked_files),
                "max_latency_increase_pct": self.max_latency_increase_pct,
                "max_cost_increase_pct": self.max_cost_increase_pct,
                "max_cost_per_conversation_usd": self.max_cost_per_conversation_usd,
            },
        }


def _launch_matches(preflight: dict, raw: object) -> bool:
    observed = _object(raw, "launched_settings")
    expected = {**preflight["limits"], "may_change": preflight["may_change"]}
    if observed.keys() != expected.keys():
        raise ValueError("launched_settings must include exactly the launch settings in the example")
    for field, planned in expected.items():
        actual = observed[field]
        if isinstance(planned, list):
            if set(_ids(actual, field)) != set(planned):
                return False
        elif _number(actual, field) != planned:
            return False
    return True


def _scenario_blockers(plan: EpochPlan, preflight: dict, evidence: dict) -> tuple[int, list[str]]:
    target = set(_ids(evidence.get("target_scenarios"), "target_scenarios"))
    held_back = set(_ids(evidence.get("held_back_scenarios"), "held_back_scenarios"))
    protected = set(_ids(evidence.get("protected_checked"), "protected_checked"))
    variants = {
        _id(scenario, "variation scenario"): _id(parent, "variation parent")
        for scenario, parent in _object(evidence.get("variation_parents"), "variation_parents").items()
    }
    failures = set(plan.failing)
    planned_protected = set(plan.protected)
    locked_test = set(plan.locked_test_cases or ())
    original_cases = failures | planned_protected | locked_test
    observed_failures = target | held_back
    blockers = []
    if not preflight["variations_required"] and variants:
        blockers.append("unplanned_variations")
    if any(
        parent not in failures or scenario in original_cases or scenario not in observed_failures
        for scenario, parent in variants.items()
    ):
        blockers.append("invalid_variation_parent")
    target_origins = {variants.get(scenario, scenario) for scenario in target}
    held_back_origins = {variants.get(scenario, scenario) for scenario in held_back}
    if target_origins & held_back_origins:
        blockers.append("target_and_holdout_overlap")
    if not target or target_origins | held_back_origins != failures:
        blockers.append("failure_coverage_differs_from_plan")
    if plan.locked_test_cases is not None and held_back_origins != failures & locked_test:
        blockers.append("held_back_ids_differ_from_locked_split")
    if not preflight["variations_required"] and len(held_back) != preflight["initial_held_back_count"]:
        blockers.append("held_back_count_differs_from_plan")
    if protected != planned_protected:
        blockers.append("protected_ids_differ_from_plan")
    return len(held_back), blockers


def review_epoch(plan: EpochPlan, raw: object) -> dict:
    """Evaluate manually normalized evidence from the Epoch review screen."""
    evidence = _object(raw, "evidence")
    if _int(evidence.get("schema_version"), "schema_version") != 1:
        raise ValueError("unsupported evidence schema_version")
    preflight = plan.preflight()
    blockers = list(preflight["blockers"])
    for field in ("environment_id", "run_id", "agent_version", "environment_version", "commit_sha"):
        if field not in evidence or evidence[field] != getattr(plan, field):
            blockers.append(f"mismatched_{field}")
    if evidence.get("plan_sha256") != plan.digest:
        blockers.append("mismatched_plan_sha256")
    epoch_id = _id(evidence.get("epoch_id"), "epoch_id")
    status = _id(evidence.get("status"), "status")
    report = {
        "schema_version": 1,
        "epoch_id": epoch_id,
        "status": status,
        "plan_sha256": plan.digest,
        "blockers": blockers,
    }
    if status != "ready_for_review":
        blockers.append("epoch_not_ready_for_review")
        return {**report, "eligible_for_human_review": False}

    if not _launch_matches(preflight, evidence.get("launched_settings")):
        blockers.append("launch_settings_differ_from_plan")
    checks = _object(evidence.get("checks"), "checks")
    if set(checks) - set(CHECKS) or any(
        value not in ("pass", "fail", "unknown", "not_run") for value in checks.values()
    ):
        raise ValueError("unrecognized check name or result")
    for check in CHECKS:
        if checks.get(check) != "pass":
            blockers.append(f"check_{check}_not_passed")
    held_back, scenario_blockers = _scenario_blockers(plan, preflight, evidence)
    blockers.extend(scenario_blockers)
    validation = evidence.get("validation")
    if validation not in ("full", "limited", "targets_only"):
        raise ValueError("validation must be full, limited or targets_only")
    if held_back < 4 or validation != "full":
        blockers.append("insufficient_held_back_validation")
    if _int(evidence.get("protected_regressions"), "protected_regressions"):
        blockers.append("protected_regressions")
    if _number(evidence.get("credits_spent"), "credits_spent") > plan.credits:
        blockers.append("credits_limit_exceeded")
    if _number(evidence.get("elapsed_seconds"), "elapsed_seconds") > plan.minutes * 60:
        blockers.append("time_limit_exceeded")
    return {
        **report,
        "candidate_id": _id(evidence.get("candidate_id"), "candidate_id"),
        "held_back_scenarios": held_back,
        "eligible_for_human_review": not blockers,
    }
