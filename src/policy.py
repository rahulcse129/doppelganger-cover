"""Release only original predictions, with an explicit frozen calibration policy."""

import json
from typing import Annotated, Literal

from pydantic import Field

from src.schema import Contract, FieldDecision, FieldId, Sha256


class CalibratedPolicy(Contract):
    threshold: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    threshold_source: Literal["calibration"]
    frozen: Literal[True]
    calibration_manifest_sha256: Sha256
    inference_identity_sha256: Sha256
    risk_version: Literal["heuristic.v1"]


def decide(original, context, risks, field_tests, *, policy=None, fatal_errors=()):
    """Without a matching calibration receipt, non-null values go to review."""
    parsed = original.get("parsed") or {}
    values = parsed.get("normalized") or {field.value: None for field in FieldId}
    try:
        raw = json.loads(original.get("raw_output") or "{}")
        if not isinstance(raw, dict):
            raw = {}
    except (ValueError, TypeError):
        raw = {}
    decisions = {}
    for field in FieldId:
        item, risk = context.fields[field], risks[field.value]
        reasons = list(risk["reasons"])
        normalized = values[field.value]
        supported = (item.answerability.value == "supported" and item.validated and item.complete
                     and bool(item.regions) and bool(item.validation_note.strip()))
        if normalized is None:
            status = "abstain"
            reasons.append("ORIGINAL_NULL_OR_INVALID_VALUE")
        elif fatal_errors:
            status = "review"
            reasons.extend(fatal_errors)
        elif policy is None:
            status = "review"
            reasons.append("CALIBRATION_POLICY_REQUIRED")
        elif not supported or risk["failed"] or not risk["passed"]:
            status = "review"
            reasons.append("SUPPORTED_PASSING_EVIDENCE_REQUIRED")
        elif risk["score"] <= policy.threshold:
            status = "accepted"
            reasons.append("FROZEN_CALIBRATION_THRESHOLD_MET")
        else:
            status = "review"
            reasons.append("RISK_ABOVE_CALIBRATED_THRESHOLD")
        value = raw.get(field.value)
        decisions[field.value] = FieldDecision(
            raw_value=None if value is None else str(value), normalized_value=normalized,
            answerability=item.answerability, region=item.regions[0] if item.regions else None,
            risk=risk["score"], status=status, reasons=list(dict.fromkeys(reasons)),
            test_ids=sorted(field_tests.get(field.value, set())),
        ).model_dump(mode="json")
    return decisions
