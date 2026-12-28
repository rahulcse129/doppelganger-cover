"""Calibration-only threshold/budget selection; no held-out labels or inference."""

from collections import Counter
from dataclasses import dataclass
import math

from src.metrics import aggregate
from src.normalization import parse_output
from src.policy import decide
from src.shared_inference import SharedInference


@dataclass(frozen=True)
class ThresholdCandidate:
    threshold: float

    def __post_init__(self):
        if not math.isfinite(self.threshold) or not 0 <= self.threshold <= 1:
            raise ValueError("Threshold must be finite and in [0,1]")


def apply_threshold(result, context, threshold):
    """An evaluated candidate, not an issued frozen policy receipt."""
    original = {"raw_output": result["original_raw_output"], "parsed": parse_output(result["original_raw_output"])}
    field_tests = {name: set(field["test_ids"]) for name, field in result["fields"].items()}
    decisions = decide(original, context, result["risks"], field_tests,
                       policy=ThresholdCandidate(threshold), fatal_errors=result["errors"])
    return {**result, "fields": decisions}


class PlanningReplay:
    """New budget journals are allowed; missing responses never load a reader."""
    mode = "planning_replay"

    def __init__(self, records_dir, identity):
        self._backend = SharedInference(records_dir, identity, mode="replay")
        self.identity_sha256 = self._backend.identity_sha256
        self.identity = self._backend.identity
        self.requested_images = []

    @property
    def new_calls(self):
        return self._backend.new_calls

    @property
    def cache_hits(self):
        return self._backend.cache_hits

    def lookup(self, image_sha256):
        return self._backend.lookup(image_sha256)

    def infer(self, image_path, image_sha256, prompt):
        self.requested_images.append(image_sha256)
        return self._backend.infer(image_path, image_sha256, prompt)


def choose_operating_point(points, *, empirical_risk_cap, target_coverage, minimum_accepted):
    if not points or not 0 <= empirical_risk_cap <= 1 or not 0 <= target_coverage <= 1 or minimum_accepted <= 0:
        raise ValueError("Invalid calibration selection specification")
    eligible = [point for point in points
                if point["summary"]["counts"].get("accepted", 0) >= minimum_accepted
                and point["summary"]["metrics"]["selective_risk"]["value"] is not None
                and point["summary"]["metrics"]["selective_risk"]["value"] <= empirical_risk_cap]
    target = [point for point in eligible if point["summary"]["metrics"]["coverage"]["value"] >= target_coverage]
    def cost(point):
        return point["summary"]["counts"].get("followup_milliseconds", 0)
    if target:
        selected = min(target, key=lambda p: (cost(p), -p["summary"]["metrics"]["coverage"]["value"], p["threshold"], p["max_tests"]))
    elif eligible:
        selected = min(eligible, key=lambda p: (-p["summary"]["metrics"]["coverage"]["value"], cost(p), p["threshold"], p["max_tests"]))
    else:
        return {"status": "no_feasible_policy", "selected": None, "coverage_target_met": False,
                "reason": "No nonempty adequately supported point meets the empirical risk cap; freeze must remain blocked"}
    return {"status": "selected", "selected": selected, "coverage_target_met": bool(target),
            "threshold_source": "calibration_only", "empirical_risk_cap": empirical_risk_cap,
            "statistical_guarantee": False}
