"""Versioned invoice and audit contracts. No model inference or truth lookup."""

from datetime import date
from decimal import Decimal, InvalidOperation
from enum import StrEnum
import re
from typing import Annotated, Literal

from pydantic import (
    BaseModel, BeforeValidator, ConfigDict, Field, StrictStr,
    computed_field, field_validator, model_validator,
)

SCHEMA_ID = "invoice.single_line.v1"
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Nonempty = Annotated[StrictStr, Field(min_length=1, pattern=r"\S")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FieldId(StrEnum):
    INVOICE_NUMBER = "invoice_number"
    INVOICE_DATE = "invoice_date"
    SUPPLIER = "supplier"
    QUANTITY = "quantity"
    UNIT_RATE = "unit_rate"
    SUBTOTAL = "subtotal"
    TAX_RATE = "tax_rate"
    TAX_AMOUNT = "tax_amount"
    TOTAL = "total"


def _decimal(value: object) -> Decimal:
    # JSON floats have already lost decimal precision. Require decimal strings.
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("use a decimal string or integer; floats are not accepted")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid decimal") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("amounts and quantities must be finite and nonnegative")
    return result


def _iso_date(value: object) -> date:
    if type(value) is date:
        return value
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("date must be an unambiguous YYYY-MM-DD string")
    return date.fromisoformat(value)


Amount = Annotated[Decimal, BeforeValidator(_decimal, json_schema_input_type=str | int)]
IsoDate = Annotated[date, BeforeValidator(_iso_date)]


class Invoice(Contract):
    """All nine keys are required; null means unsupported, never zero.

    This is the normalized contract, not a parser for raw model text. Source
    text, date ambiguity and normalization reasons belong in field decisions.
    tax_rate is percentage points: '18' means 18%, not 0.18.
    """

    invoice_number: Nonempty | None
    invoice_date: IsoDate | None
    supplier: Nonempty | None
    quantity: Amount | None
    unit_rate: Amount | None
    subtotal: Amount | None
    tax_rate: Amount | None
    tax_amount: Amount | None
    total: Amount | None


class Status(StrEnum):
    ACCEPTED = "accepted"
    REVIEW = "review"
    ABSTAIN = "abstain"


class Answerability(StrEnum):
    # These describe available evidence, not hidden evaluation labels.
    SUPPORTED = "supported"
    ABSENT = "absent"
    ILLEGIBLE = "illegible"
    AMBIGUOUS = "ambiguous"
    UNKNOWN = "unknown"


class ErrorCode(StrEnum):
    INVALID_FILE = "INVALID_FILE"
    NO_GPU = "NO_GPU"
    MODEL_LOAD_FAILED = "MODEL_LOAD_FAILED"
    INVALID_JSON = "INVALID_JSON"
    NO_ELIGIBLE_TEST = "NO_ELIGIBLE_TEST"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    TIMEOUT = "TIMEOUT"


class Region(Contract):
    """Pixel rectangle on page 1, origin at top left, end exclusive."""

    page: Literal[1] = 1
    x0: Annotated[int, Field(strict=True, ge=0)]
    y0: Annotated[int, Field(strict=True, ge=0)]
    x1: Annotated[int, Field(strict=True, gt=0)]
    y1: Annotated[int, Field(strict=True, gt=0)]
    source: Literal["patram_proposal", "validated_localizer", "synthetic_diagnostic"]

    @model_validator(mode="after")
    def ordered(self) -> "Region":
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError("region must have positive width and height")
        return self


class Provenance(Contract):
    mode: Literal["live", "replay"]
    model_id: Literal["bharatgenai/Patram1.5-7B"]
    model_revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    precision: Nonempty
    prompt_id: Nonempty
    prompt_sha256: Sha256
    config_sha256: Sha256
    # A replay points to actual saved model output, not invented fixture values.
    source_record_id: Nonempty | None = None

    @model_validator(mode="after")
    def replay_has_source(self) -> "Provenance":
        if self.mode == "replay" and self.source_record_id is None:
            raise ValueError("replay requires the original inference record ID")
        return self


class FieldDecision(Contract):
    raw_value: StrictStr | None
    normalized_value: StrictStr | None
    answerability: Answerability
    region: Region | None
    # Heuristic until calibration; never presented as a probability.
    risk: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] | None
    status: Status
    reasons: Annotated[list[Nonempty], Field(min_length=1)]
    test_ids: list[Nonempty]

    @model_validator(mode="after")
    def release_requirements(self) -> "FieldDecision":
        if len(set(self.test_ids)) != len(self.test_ids):
            raise ValueError("test IDs must be unique")
        if self.status == Status.ACCEPTED:
            if self.normalized_value is None or self.risk is None:
                raise ValueError("acceptance requires a value and assessed risk")
            if self.answerability != Answerability.SUPPORTED:
                raise ValueError("acceptance requires supported evidence")
        if self.status == Status.ABSTAIN and self.normalized_value is not None:
            raise ValueError("non-null original predictions must be routed to review")
        return self

    @computed_field
    @property
    def released_value(self) -> str | None:
        return self.normalized_value if self.status == Status.ACCEPTED else None


class Relation(Contract):
    field_id: FieldId
    kind: Literal["equals_replacement", "equals_baseline", "is_null"]
    expected_value: StrictStr | None
    observed_value: StrictStr | None
    outcome: Literal["pass", "fail", "not_evaluated"]

    @model_validator(mode="after")
    def sound_outcome(self) -> "Relation":
        if (self.kind == "is_null") != (self.expected_value is None):
            raise ValueError("only is_null relations have a null expectation")
        if self.outcome != "not_evaluated":
            matches = self.expected_value == self.observed_value
            if (self.outcome == "pass") != matches:
                raise ValueError("outcome disagrees with normalized observed value")
        return self


class TestRecord(Contract):
    test_id: Nonempty
    operator: Literal["value_swap", "evidence_drop", "distractor_shift", "scan_stress"]
    parameters: dict[str, str | int | bool | None]
    original_sha256: Sha256
    transformed_sha256: Sha256
    validity: Literal["valid", "invalid", "ineligible"]
    validity_reason: Nonempty
    region: Region | None
    relations: list[Relation]
    estimated_seconds: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    latency_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    inference_record_id: Nonempty | None

    @model_validator(mode="after")
    def valid_evidence(self) -> "TestRecord":
        scored = any(r.outcome != "not_evaluated" for r in self.relations)
        if self.validity != "valid" and scored:
            raise ValueError("invalid or ineligible edits cannot earn pass/fail evidence")
        if scored and self.inference_record_id is None:
            raise ValueError("scored relations require a genuine inference record")
        if self.validity == "valid" and self.original_sha256 == self.transformed_sha256:
            raise ValueError("a valid image transformation must change the image")
        return self


class VerificationResult(Contract):
    schema_id: Literal["invoice.single_line.v1"] = SCHEMA_ID
    document_id: Nonempty
    original_sha256: Sha256
    # Split/family are optional audit metadata, never field truth or edit boxes.
    template_family: Nonempty | None
    split: Literal["development", "calibration", "held_out", "external", "unseen"]
    evidence_mode: Literal["runtime", "metadata_assisted_diagnostic"]
    provenance: Provenance
    raw_output: StrictStr
    fields: dict[FieldId, FieldDecision]
    tests: list[TestRecord]
    skip_reasons: list[Nonempty]
    errors: list[ErrorCode]
    latency_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]

    @field_validator("fields")
    @classmethod
    def complete_schema(cls, value: dict) -> dict:
        if set(value) != set(FieldId):
            raise ValueError("result must contain every canonical invoice field")
        return value

    @model_validator(mode="after")
    def consistent_audit(self) -> "VerificationResult":
        Invoice.model_validate({key.value: item.normalized_value for key, item in self.fields.items()})
        ids = [test.test_id for test in self.tests]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate test records")
        for test in self.tests:
            if test.original_sha256 != self.original_sha256:
                raise ValueError("test source hash does not match the original")
        for decision in self.fields.values():
            if not set(decision.test_ids).issubset(ids):
                raise ValueError("field references an unknown test")
        regions = [d.region for d in self.fields.values()] + [t.region for t in self.tests]
        if self.evidence_mode == "runtime" and any(
            r is not None and r.source == "synthetic_diagnostic" for r in regions
        ):
            raise ValueError("synthetic truth boxes cannot be runtime evidence")
        if self.errors and any(d.status == Status.ACCEPTED for d in self.fields.values()):
            raise ValueError("job-level errors must fail closed")
        return self
