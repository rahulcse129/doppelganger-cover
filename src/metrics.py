"""Evaluation-only counts and document bootstrap. Never imported by the reader."""

from collections import Counter
import random

from src.normalization import parse_output
from src.schema import FieldDecision, FieldId, Invoice


RATIOS = {
    "normalized_exact_match": ("correct_original", "fields"),
    "coverage": ("accepted", "fields"),
    "selective_risk": ("incorrect_accepted", "accepted"),
    "silent_error_rate": ("incorrect_accepted", "fields"),
    "error_detection_recall": ("flagged_errors", "incorrect_original"),
    "false_rejection_rate": ("false_rejections", "correct_answerable_original"),
    "absent_field_hallucination_rate": ("absent_hallucinations", "absent_fields"),
    "valid_test_pass_rate": ("passed_relations", "evaluated_relations"),
    "invalid_test_rate": ("invalid_tests", "constructed_tests"),
}


def document_counts(result, label, construction_states=()):
    """All nine source fields stay in denominators, even when parsing fails."""
    truth = Invoice.model_validate(label["truth"]).model_dump(mode="json")
    if set(label["answerability"]) != set(truth) or set(result["fields"]) != set(truth):
        raise ValueError("Nine complete truth/answerability/decision entries required")
    if result["document_id"] != label["document_id"] or result["original_sha256"] != label["sha256"]:
        raise ValueError("Evaluation source identity differs")
    parsed = parse_output(result["original_raw_output"])
    if parsed["normalized"] != result["original_normalized"]:
        raise ValueError("Original normalized values differ from saved raw output")
    prediction = Invoice.model_validate(parsed["normalized"]).model_dump(mode="json") if parsed["normalized"] is not None else None
    typed_truth = Invoice.model_validate(truth).model_dump()
    typed_prediction = Invoice.model_validate(prediction).model_dump() if prediction is not None else None
    counts = Counter(documents=1, fields=9, parse_failures=int(parsed["error"] is not None),
                     native_null_fields=len(parsed["native_null_fields"]), normalization_error_fields=len(parsed["field_errors"]))
    for field in FieldId:
        name = field.value
        decision_data = {key: value for key, value in result["fields"][name].items() if key != "released_value"}
        decision = FieldDecision.model_validate(decision_data)
        original = prediction[name] if prediction is not None else None
        if decision.normalized_value != original or result["fields"][name].get("released_value") != decision.released_value:
            raise ValueError("A decision changed the original prediction or released value")
        invalid = name in parsed["field_errors"] and parsed["field_errors"][name]["code"] != "AMBIGUOUS_DATE"
        correct = typed_prediction is not None and not invalid and typed_prediction[name] == typed_truth[name]
        accepted = decision.status.value == "accepted"
        counts["correct_original"] += int(correct)
        counts["incorrect_original"] += int(not correct)
        counts["accepted"] += int(accepted)
        counts["incorrect_accepted"] += int(accepted and not correct)
        counts["flagged_errors"] += int(not correct and not accepted)
        answerable = label["answerability"][name] == "supported" and truth[name] is not None
        counts["correct_answerable_original"] += int(correct and answerable)
        counts["false_rejections"] += int(correct and answerable and not accepted)
        counts["native_null_misses"] += int(not correct and answerable and name in parsed["native_null_fields"])
        counts["normalization_null_misses"] += int(not correct and answerable and original is None and name in parsed["field_errors"])
        if label["answerability"][name] == "absent":
            counts["absent_fields"] += 1
            if parsed["normalized"] is None:
                counts["unobserved_absent_fields"] += 1
            else:
                counts["absent_hallucinations"] += int(name not in parsed["native_null_fields"])
        counts["ambiguous_fields"] += int(label["answerability"][name] == "ambiguous")
        counts["illegible_fields"] += int(label["answerability"][name] == "illegible")
    for test in result.get("tests", []):
        # A shared image can carry multiple audits; count each field/relation once.
        unique = {}
        for evaluation in test["evaluations"]:
            for relation in evaluation["relations"]:
                key = (relation["field_id"], relation["kind"])
                if key in unique and unique[key] != relation["outcome"]:
                    raise ValueError("Conflicting shared relation outcomes")
                unique[key] = relation["outcome"]
        counts["passed_relations"] += sum(outcome == "pass" for outcome in unique.values())
        counts["evaluated_relations"] += sum(outcome in {"pass", "fail"} for outcome in unique.values())
        counts["not_evaluated_relations"] += sum(outcome == "not_evaluated" for outcome in unique.values())
    for state in construction_states:
        if state not in {"valid", "invalid", "ineligible"}:
            raise ValueError("Unknown construction validity")
        counts["candidate_tests"] += 1
        counts["constructed_tests"] += int(state != "ineligible")
        counts["invalid_tests"] += int(state == "invalid")
        counts["ineligible_tests"] += int(state == "ineligible")
    counts["followup_reads"] = result["budget"]["unique_selected_reads"]
    counts["followup_milliseconds"] = result["budget"]["historical_measured_seconds"] * 1000
    counts["baseline_milliseconds"] = result.get("original_inference", {}).get("historical_seconds", 0) * 1000
    return dict(counts)


def summarize(counts):
    counts = Counter(counts)
    ratios = {}
    for name, (numerator, denominator) in RATIOS.items():
        defined = counts[denominator] > 0
        if name == "absent_field_hallucination_rate" and counts["unobserved_absent_fields"]:
            defined = False
        ratios[name] = {"numerator": counts[numerator], "denominator": counts[denominator],
                        "value": counts[numerator] / counts[denominator] if defined else None}
    return {"counts": dict(counts), "metrics": ratios,
            "absent_predictions_complete": counts["unobserved_absent_fields"] == 0,
            "cost_kind": "reader_wall_time_not_gpu_kernel_time",
            "native_null_misses_reported_separately": True}


def aggregate(documents):
    counts = Counter()
    for document in documents:
        counts.update(document)
    return summarize(counts)


def _percentile(values, fraction):
    values = sorted(values)
    index = (len(values)-1) * fraction
    lower = int(index)
    return values[lower] + (values[min(lower+1, len(values)-1)]-values[lower]) * (index-lower)


def bootstrap_documents(documents, samples=2000, seed=20261225):
    if type(samples) is not int or samples <= 0 or not documents:
        raise ValueError("Nonempty documents and positive bootstrap sample count required")
    generator = random.Random(seed)
    values = {name: [] for name in RATIOS}
    for _ in range(samples):
        summary = aggregate([generator.choice(documents) for _ in documents])
        for name, metric in summary["metrics"].items():
            if metric["value"] is not None:
                values[name].append(metric["value"])
    return {"unit": "document", "samples": samples, "seed": seed, "confidence": 0.95,
            "intervals": {name: {"low": _percentile(items, 0.025) if items else None,
                                  "high": _percentile(items, 0.975) if items else None,
                                  "defined_samples": len(items)} for name, items in values.items()},
            "limitation": "Descriptive document bootstrap; only three calibration families, not an independence guarantee"}
