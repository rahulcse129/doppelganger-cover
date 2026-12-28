"""Strict phase-0 experiment contract; drafts are never inference-ready."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator
import yaml

from src.schema import Contract, FieldId

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Ratio = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Split = Literal["development", "calibration", "held_out", "external"]


class Scope(Contract):
    pages: Literal[1]
    line_items: Literal[1]
    currency: Literal["INR"]
    input_formats: list[Literal["png", "jpeg", "pdf"]]


class ModelConfig(Contract):
    model_id: Literal["bharatgenai/Patram1.5-7B"]
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")] | None
    precision: Literal["bf16", "fp16", "fp32", "4bit"] | None
    do_sample: Literal[False]
    frozen_weights: Literal[True]
    custom_code_reviewed: bool


class SplitCounts(Contract):
    development: Annotated[int, Field(strict=True, gt=0)]
    calibration: Annotated[int, Field(strict=True, gt=0)]
    held_out: Annotated[int, Field(strict=True, gt=0)]
    external: Annotated[int, Field(strict=True, ge=0)]


class DatasetConfig(Contract):
    name: Literal["MorphBench-India"]
    status: Literal["proposed", "frozen"]
    split_unit: Literal["template_family"]
    counts: SplitCounts
    family_assignments: dict[str, Split]
    permitted_sources: list[Literal["synthetic", "public_licensed", "explicitly_permitted"]]
    forbidden_sources: list[str]
    external_license_verified: bool


class SchedulerConfig(Contract):
    max_tests: Annotated[int, Field(strict=True, ge=0)]
    max_estimated_seconds: Positive | None
    estimated_test_seconds: Positive | None
    epsilon: Positive
    importance: dict[FieldId, Positive]
    eligible_utility: Literal[1]
    inapplicable_utility: Literal[0]

    @model_validator(mode="after")
    def all_weights(self) -> "SchedulerConfig":
        if set(self.importance) != set(FieldId):
            raise ValueError("importance must specify every invoice field")
        return self


class PolicyConfig(Contract):
    risk_kind: Literal["heuristic"]
    release_threshold: Ratio | None
    threshold_source: Literal["calibration_only"]
    frozen: bool

    @model_validator(mode="after")
    def frozen_threshold(self) -> "PolicyConfig":
        if self.frozen and self.release_threshold is None:
            raise ValueError("a frozen policy requires a calibrated threshold")
        return self


class EvaluationConfig(Contract):
    methods: list[Literal["vanilla", "self_check", "random", "fixed_order", "exhaustive", "cover"]]
    ablations: list[Literal["no_test_selective", "per_field", "no_adaptive_priority"]]
    metrics: list[str]
    bootstrap_unit: Literal["document"]
    bootstrap_samples: Annotated[int, Field(strict=True, gt=0)]
    null_denominator: None
    shared_candidate_pool: Literal[True]
    prohibit_test_tuning: Literal[True]

    @model_validator(mode="after")
    def methods_complete(self) -> "EvaluationConfig":
        required = {"vanilla", "self_check", "random", "fixed_order", "exhaustive", "cover"}
        if set(self.methods) != required or len(self.methods) != len(required):
            raise ValueError("all six distinct comparison methods are required")
        return self


class Targets(Contract):
    status: Literal["proposed_not_achieved"]
    silent_error_relative_reduction: Ratio
    coverage: Ratio
    error_detection_recall: Ratio
    gpu_seconds_reduction_vs_exhaustive: Ratio


class ExperimentConfig(Contract):
    contract_version: Literal[1]
    schema_id: Literal["invoice.single_line.v1"]
    seed: Annotated[int, Field(strict=True, ge=0)]
    scope: Scope
    model: ModelConfig
    dataset: DatasetConfig
    scheduler: SchedulerConfig
    policy: PolicyConfig
    evaluation: EvaluationConfig
    targets: Targets

    def blockers(self) -> list[str]:
        """Prerequisites for frozen evaluation, not a GPU availability claim."""
        items = []
        if self.model.revision is None:
            items.append("Patram immutable revision is not pinned")
        if self.model.precision is None:
            items.append("Patram working precision is not measured")
        if not self.model.custom_code_reviewed:
            items.append("Patram custom code review is not recorded")
        if self.dataset.status != "frozen":
            items.append("dataset split and hashes are not frozen")
        families = set(self.dataset.family_assignments.values())
        if not {"development", "calibration", "held_out"}.issubset(families):
            items.append("disjoint synthetic template families are not assigned")
        if self.dataset.counts.external and not self.dataset.external_license_verified:
            items.append("external data permissions are not verified")
        if self.scheduler.estimated_test_seconds is None:
            items.append("test cost needs development GPU measurements")
        if self.scheduler.max_estimated_seconds is None:
            items.append("follow-up seconds budget is not chosen")
        if not self.policy.frozen or self.policy.release_threshold is None:
            items.append("release policy needs calibration and freezing")
        return items


def load_config(path: str | Path) -> ExperimentConfig:
    return ExperimentConfig.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
