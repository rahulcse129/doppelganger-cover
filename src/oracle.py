"""Relation checking, separate from edit validity, without model calls or corrections."""

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation

from src.schema import Invoice


NUMERIC = {"quantity", "unit_rate", "subtotal", "tax_rate", "tax_amount", "total"}
MONEY = {"unit_rate", "subtotal", "tax_amount", "total"}


@dataclass(frozen=True)
class RelationOutcome:
    field_id: str
    kind: str
    expected_value: str | None
    observed_value: str | None
    outcome: str
    reason: str
    numeric_delta: str | None = None
    tolerance: str = "0"


def compare(field, expected, observed, money_tolerance=Decimal("0")):
    tolerance = Decimal(money_tolerance) if field in MONEY else Decimal(0)
    if not tolerance.is_finite() or tolerance < 0:
        raise ValueError("Tolerance must be finite and nonnegative")
    if expected is None or observed is None:
        return expected is observed, None, str(tolerance)
    if field in NUMERIC:
        try:
            a, b = Decimal(expected), Decimal(observed)
            if not a.is_finite() or not b.is_finite():
                return False, None, str(tolerance)
            delta = abs(a - b)
            return delta <= tolerance, str(delta), str(tolerance)
        except (InvalidOperation, ValueError, TypeError):
            return False, None, str(tolerance)
    return expected == observed, None, "0"


def evaluate(transform, parsed, inference_record_id=None, money_tolerance=Decimal("0")):
    outcomes = []
    try:
        normalized_valid = parsed.get("normalized") is not None and Invoice.model_validate(parsed["normalized"]) is not None
    except (ValueError, TypeError):
        normalized_valid = False
    for relation in transform.relations:
        observed = None
        delta, tolerance = None, "0"
        if transform.validity != "valid":
            outcome, reason = "not_evaluated", "EDIT_NOT_VALID"
        elif not inference_record_id:
            outcome, reason = "not_evaluated", "INFERENCE_PROVENANCE_MISSING"
        elif parsed.get("error") or not normalized_valid:
            outcome, reason = "not_evaluated", "MODEL_PARSE_FAILURE"
        else:
            observed = parsed["normalized"].get(relation.field_id)
            if relation.field_id in parsed.get("field_errors", {}):
                outcome, reason = "fail", "FIELD_NORMALIZATION_REQUIRES_REVIEW"
            elif relation.kind == "is_null":
                passed = observed is None and relation.field_id in parsed.get("native_null_fields", [])
                outcome, reason = ("pass", "EXPLICIT_NATIVE_NULL") if passed else ("fail", "EXPECTED_EXPLICIT_NATIVE_NULL")
            else:
                passed, delta, tolerance = compare(relation.field_id, relation.expected_value, observed, money_tolerance)
                outcome, reason = ("pass", "RELATION_SATISFIED") if passed else ("fail", "RELATION_DISAGREEMENT")
        outcomes.append(RelationOutcome(relation.field_id, relation.kind, relation.expected_value,
                                        observed, outcome, reason, delta, tolerance))
    return {"test_id": transform.test_id, "edit_validity": transform.validity,
            "inference_record_id": inference_record_id,
            "relations": [asdict(outcome) for outcome in outcomes],
            "passed": sum(outcome.outcome == "pass" for outcome in outcomes),
            "failed": sum(outcome.outcome == "fail" for outcome in outcomes),
            "not_evaluated": sum(outcome.outcome == "not_evaluated" for outcome in outcomes),
            "passing_relations_do_not_prove_original_correctness": True}
