"""Transparent heuristic priorities, never calibrated probabilities or truth scores."""

from decimal import Decimal, ROUND_HALF_UP

from src.schema import FieldId


RISK_VERSION = "heuristic.v1"


def initial_risk(parsed, context):
    result = {}
    values = parsed.get("normalized") or {}
    for field in FieldId:
        evidence = context.fields[field]
        reasons = ["HEURISTIC_NOT_A_PROBABILITY"]
        score = 0.5
        if parsed.get("error") or field.value in parsed.get("field_errors", {}):
            score = 1.0
            reasons.append("ORIGINAL_PARSE_OR_NORMALIZATION_ERROR")
        elif values.get(field.value) is None:
            score = 0.9
            reasons.append("ORIGINAL_NULL")
        if (not evidence.validated or not evidence.complete or not evidence.regions
                or not evidence.validation_note.strip()):
            score = max(score, 0.85)
            reasons.append("LOCALIZATION_UNVERIFIED")
        if evidence.answerability.value != "supported":
            score = max(score, 0.9)
            reasons.append("EVIDENCE_NOT_SUPPORTED")
        if field.value in parsed.get("actions", {}):
            score = max(score, 0.6)
            reasons.append("NORMALIZATION_ACTION")
        result[field.value] = {"score": score, "reasons": reasons, "passed": 0, "failed": 0}
    for relation in context.equations:
        try:
            a, b, observed = [Decimal(values.get(name.value)) for name in relation.fields]
            expected = a*b if relation.kind == "product" else a*b/100 if relation.kind == "percentage" else a+b
            if expected.quantize(Decimal(context.money_quantum), rounding=ROUND_HALF_UP) != observed:
                for field in relation.fields:
                    result[field.value]["score"] = max(0.8, result[field.value]["score"])
                    result[field.value]["reasons"].append("DECLARED_ARITHMETIC_DISAGREEMENT")
        except (TypeError, ValueError, ArithmeticError):
            continue
    return result


def update_risk(risks, outcomes):
    """One pass discount per distinct field/relation; failures are sticky."""
    for outcome in outcomes:
        item = risks[outcome["field_id"]]
        if outcome["outcome"] == "fail":
            item["failed"] += 1
            item["score"] = 1.0
            if "RELATION_DISAGREEMENT" not in item["reasons"]:
                item["reasons"].append("RELATION_DISAGREEMENT")
        elif outcome["outcome"] == "pass":
            item["passed"] += 1
            if not item["failed"]:
                item["score"] = max(0.05, item["score"] * 0.5)
            if "RELATION_AGREEMENT_IS_NOT_PROOF" not in item["reasons"]:
                item["reasons"].append("RELATION_AGREEMENT_IS_NOT_PROOF")
