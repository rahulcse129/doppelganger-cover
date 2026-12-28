"""Deterministic COVER selection, durable reservations and shared schema inference."""

from dataclasses import dataclass
import json
import math
from pathlib import Path

from src.normalization import parse_output
from src.evidence import EvidenceContext
from src.operators import distractor, evidence_drop, value_swap
from src.oracle import evaluate
from src.phase1 import SetupError, canonical, digest, write_json
from src.policy import decide
from src.risk import RISK_VERSION, initial_risk, update_risk
from src.schema import FieldId, Invoice
from src.shared_inference import exclusive_run


IMPORTANCE = {field.value: (2.0 if field.value in {"total", "tax_rate", "tax_amount"} else 1.0) for field in FieldId}


@dataclass(frozen=True)
class Budget:
    max_tests: int = 2
    max_estimated_seconds: float = 100.0

    def __post_init__(self):
        if type(self.max_tests) is not int or self.max_tests < 0:
            raise ValueError("max_tests must be a nonnegative integer")
        if not math.isfinite(self.max_estimated_seconds) or self.max_estimated_seconds < 0:
            raise ValueError("seconds budget must be finite and nonnegative")


@dataclass(frozen=True)
class Candidate:
    transform: object
    estimated_seconds: float

    def __post_init__(self):
        if not math.isfinite(self.estimated_seconds) or self.estimated_seconds <= 0:
            raise ValueError("Candidate cost must be finite and positive")


def candidate_pool(source, context, normalized, output_dir, estimated_seconds=50.0):
    """A small fixed pool; no ground-truth values or dataset loading."""
    suffix = context.original_sha256[:8]
    replacements = {"invoice_number": "VS-" + suffix}
    if normalized.get("invoice_number") == replacements["invoice_number"]:
        replacements["invoice_number"] = "VX-" + suffix
    supplier = "Nila Supply" if normalized.get("supplier") != "Nila Supply" else "Tara Supply"
    transforms = [
        value_swap.apply(source, context, normalized, replacements, output_dir),
        evidence_drop.apply(source, context, normalized, "total", output_dir),
        distractor.apply(source, context, normalized, "total", {"supplier": supplier}, output_dir),
    ]
    return [Candidate(transform, estimated_seconds) for transform in transforms]


def _relation_key(relation):
    return (relation.field_id, relation.kind)


def _verify_copy(transform):
    try:
        return (digest(Path(transform.transformed_path).read_bytes()) == transform.transformed_sha256
                and digest(Path(transform.mask_path).read_bytes()) == transform.mask_sha256)
    except (OSError, TypeError):
        return False


def semantic_transform(transform):
    """Artifact locations can move; bytes, relations and construction identity cannot."""
    return {name: value for name, value in transform.to_dict().items()
            if name not in {"transformed_path", "mask_path"}}


def _run_cover(source, original, context, candidates, backend, prompt, budget, journal_path,
              *, policy=None, importance=None, epsilon=0.000001):
    """Cache hits consume logical budget and historical cost, no additional call.

    Only selected responses are read. A crash after a durable reservation without
    a saved response is indeterminate; it cannot automatically repeat the call.
    """
    if not math.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("epsilon must be finite and positive")
    weights = IMPORTANCE if importance is None else importance
    if set(weights) != {field.value for field in FieldId} or any(not math.isfinite(v) or v <= 0 for v in weights.values()):
        raise ValueError("Positive weights required for all fields")
    if policy is not None and policy.inference_identity_sha256 != backend.identity_sha256:
        raise SetupError("POLICY_MISMATCH", "Calibration receipt does not match this inference identity")
    if original.get("origin") != "live_patram" or not original.get("record_id"):
        raise SetupError("INVALID_BASELINE", "Verification requires an identified actual original response")
    source_sha = digest(Path(source).read_bytes())
    if source_sha != context.original_sha256 or original.get("original_sha256") != source_sha:
        raise SetupError("INPUT_CHANGED", "Original source and baseline do not match")
    parsed = original.get("parsed") or parse_output(original.get("raw_output"))
    if original.get("raw_output") is not None and parsed != parse_output(original["raw_output"]):
        raise SetupError("INVALID_BASELINE", "Original normalization differs from its saved raw response")
    if parsed.get("normalized") is not None:
        Invoice.model_validate(parsed["normalized"])
    risks = initial_risk(parsed, context)
    groups, skips = {}, []
    for candidate in sorted(candidates, key=lambda item: item.transform.test_id):
        transform = candidate.transform
        reason = None
        if transform.validity != "valid":
            reason = transform.reason
        elif transform.original_sha256 != source_sha or transform.evidence_mode != context.mode:
            reason = "CANDIDATE_SOURCE_OR_MODE_MISMATCH"
        elif not transform.relations or not _verify_copy(transform):
            reason = "CANDIDATE_COPY_OR_MASK_INVALID"
        if reason:
            skips.append({"test_id": transform.test_id, "validity": transform.validity, "reason": reason})
            continue
        group = groups.setdefault(transform.transformed_sha256, [])
        if not any(item.transform.test_id == transform.test_id for item in group):
            group.append(candidate)
    for group in groups.values():
        seen = {}
        for candidate in group:
            for relation in candidate.transform.relations:
                key = _relation_key(relation)
                if key in seen and seen[key] != relation.expected_value:
                    raise SetupError("CONFLICTING_RELATIONS", "One shared image has contradictory expected relations")
                seen[key] = relation.expected_value
    request = {"source": source_sha, "original_record_id": original.get("record_id"),
               "original_sha256": digest(canonical(original)), "evidence": context.model_dump(mode="json"),
               "budget": budget.__dict__, "identity": backend.identity_sha256,
               "prompt_sha256": digest(prompt.encode()), "risk_version": RISK_VERSION,
               "policy": policy.model_dump(mode="json") if policy else None, "importance": weights, "epsilon": epsilon,
               "candidates": [{"transform": semantic_transform(item.transform), "estimated_seconds": item.estimated_seconds}
                              for item in sorted(candidates, key=lambda x: x.transform.test_id)]}
    request_sha = digest(canonical(request))
    journal_path = Path(journal_path)
    journal = {"request_sha256": request_sha, "attempts": []}
    if journal_path.exists():
        envelope = json.loads(journal_path.read_text(encoding="utf-8"))
        journal = envelope["payload"]
        if envelope["payload_sha256"] != digest(canonical(journal)) or journal["request_sha256"] != request_sha:
            raise SetupError("RUN_CONFIG_CHANGED", "Existing scheduler journal differs; use a new run directory")
    elif backend.mode == "replay":
        raise SetupError("CACHE_MISS", "Replay requires the original selection journal")
    else:
        write_json(journal_path, {"payload": journal, "payload_sha256": digest(canonical(journal))})
    coverage, executed, selected, field_tests = set(), [], set(), {field.value: set() for field in FieldId}
    planned, measured, spent = 0.0, 0.0, 0
    errors, stop, trace = [], None, []
    new_before, hits_before = backend.new_calls, backend.cache_hits
    if original.get("error") or parsed.get("error"):
        errors.append(original.get("error") or parsed["error"])
        stop = "ORIGINAL_INFERENCE_FAILED"
    while stop is None:
        if measured > budget.max_estimated_seconds:
            stop = "ACTUAL_SECONDS_OVERRUN"
            break
        ranking = []
        for image_sha, group in groups.items():
            if image_sha in selected:
                continue
            cost = max(candidate.estimated_seconds for candidate in group)
            relations = {_relation_key(relation) for candidate in group for relation in candidate.transform.relations}
            utility = sum(weights[field] * risks[field]["score"] for field, kind in sorted(relations - coverage))
            ranking.append({"image_sha256": image_sha, "test_ids": sorted(c.transform.test_id for c in group),
                            "estimated_seconds": cost, "utility": utility, "score": utility/(cost+epsilon),
                            "fits": spent < budget.max_tests and max(planned, measured)+cost <= budget.max_estimated_seconds})
        ranking.sort(key=lambda item: (-item["score"], item["test_ids"][0], item["image_sha256"]))
        affordable = [item for item in ranking if item["fits"] and item["utility"] > 0]
        if not affordable:
            stop = ("NO_ELIGIBLE_TEST" if not groups else "CANDIDATES_EXHAUSTED" if not ranking else
                    "MAX_TESTS_REACHED" if spent >= budget.max_tests else
                    "INSUFFICIENT_SECONDS" if any(item["utility"] > 0 for item in ranking) else "NO_MARGINAL_UTILITY")
            break
        choice = affordable[0]
        slot = len(executed)
        reservation = {"image_sha256": choice["image_sha256"], "test_ids": choice["test_ids"],
                       "estimated_seconds": choice["estimated_seconds"]}
        if slot < len(journal["attempts"]):
            if journal["attempts"][slot] != reservation:
                raise SetupError("INVALID_JOURNAL", "Resumed scheduler selection changed")
            if backend.lookup(choice["image_sha256"]) is None:
                raise SetupError("INDETERMINATE_ATTEMPT", "A reserved call has no saved response; automatic retry is blocked")
        elif backend.mode == "replay":
            raise SetupError("CACHE_MISS", "Replay cannot execute an unrecorded selection")
        else:
            journal["attempts"].append(reservation)
            write_json(journal_path, {"payload": journal, "payload_sha256": digest(canonical(journal))})
        spent += 1
        planned += choice["estimated_seconds"]
        group = groups[choice["image_sha256"]]
        if any(not _verify_copy(candidate.transform) for candidate in group):
            raise SetupError("INPUT_CHANGED", "A selected test image or mask changed")
        record = backend.infer(group[0].transform.transformed_path, choice["image_sha256"], prompt)
        measured += record["latency_ms"] / 1000
        selected.add(choice["image_sha256"])
        all_outcomes, evaluations = {}, []
        valid_parsed = record["parsed"] if record["parsed"] is not None and not record["error"] else {"error": record["error"]}
        for candidate in group:
            outcome = evaluate(candidate.transform, valid_parsed, record["record_id"])
            evaluations.append(outcome)
            for relation in outcome["relations"]:
                key = (relation["field_id"], relation["kind"])
                all_outcomes[key] = relation
                field_tests[relation["field_id"]].add(candidate.transform.test_id)
        new_outcomes = [value for key, value in all_outcomes.items() if key not in coverage or value["outcome"] == "fail"]
        update_risk(risks, new_outcomes)
        coverage.update(key for key, value in all_outcomes.items() if value["outcome"] in {"pass", "fail"})
        executed.append({**reservation, "inference_record_id": record["record_id"], "cache_key": record["cache_key"],
                         "latency_ms": record["latency_ms"], "error": record["error"], "evaluations": evaluations})
        trace.append({"step": spent, "ranking": ranking, "selected": choice["image_sha256"],
                      "planned_seconds": planned, "measured_seconds": measured})
        if record["error"]:
            errors.append(record["error"])
            stop = "FOLLOWUP_INFERENCE_FAILED"
    if len(journal["attempts"]) != len(executed):
        raise SetupError("INVALID_JOURNAL", "Journal contains an unconsumed reservation")
    if digest(Path(source).read_bytes()) != source_sha:
        raise SetupError("INPUT_CHANGED", "Original source changed during verification")
    return {"audit_version": "cover.audit.v1", "document_id": original.get("document_id"),
            "original_record_id": original.get("record_id"), "original_sha256": source_sha,
            "original_raw_output": original.get("raw_output"), "original_normalized": parsed.get("normalized"),
            "evidence_mode": context.mode, "inference_identity_sha256": backend.identity_sha256,
            "request_sha256": request_sha, "risk_version": RISK_VERSION,
            "fields": decide(original, context, risks, field_tests, policy=policy, fatal_errors=errors),
            "risks": risks, "tests": executed, "skip_reasons": skips, "errors": errors, "stop_reason": stop,
            "budget": {**budget.__dict__, "unique_selected_reads": spent, "estimated_seconds_charged": planned,
                       "historical_measured_seconds": measured, "actual_seconds_overrun": measured > budget.max_estimated_seconds,
                       "new_calls_this_process": backend.new_calls-new_before, "cache_hits_this_process": backend.cache_hits-hits_before,
                       "baseline_excluded": True, "cache_hits_consume_logical_budget": True},
            "coverage": [list(key) for key in sorted(coverage)], "trace": trace,
            "passing_relations_do_not_prove_original_correctness": True}


def run_cover(source, original, context, candidates, backend, prompt, budget, journal_path,
              *, policy=None, importance=None, epsilon=0.000001):
    with exclusive_run(Path(journal_path).with_suffix(".lock")):
        return _run_cover(source, original, context, candidates, backend, prompt, budget, journal_path,
                          policy=policy, importance=importance, epsilon=epsilon)


def verify_document(document_id, source, context, backend, prompt, budget, run_dir,
                    *, estimated_seconds=50.0, policy=None):
    """Live/replay extraction-to-decision path; the original read is outside the cap."""
    context = EvidenceContext.model_validate(context.model_dump(mode="json"))
    run_dir = Path(run_dir)
    with exclusive_run(run_dir / "document.lock"):
        source_sha = digest(Path(source).read_bytes())
        if source_sha != context.original_sha256:
            raise SetupError("INPUT_CHANGED", "Original image differs from its evidence context")
        path = run_dir / "baseline_reservation.json"
        reservation = {"document_id": document_id, "original_sha256": source_sha,
                       "identity_sha256": backend.identity_sha256}
        if path.exists():
            if json.loads(path.read_text(encoding="utf-8")) != reservation:
                raise SetupError("RUN_CONFIG_CHANGED", "Baseline request changed")
            if backend.lookup(source_sha) is None:
                raise SetupError("INDETERMINATE_ATTEMPT", "Original extraction was reserved without a saved response")
        elif backend.mode == "replay":
            raise SetupError("CACHE_MISS", "Original extraction reservation is missing")
        else:
            write_json(path, reservation)
        calls_before = backend.new_calls
        original = backend.infer(source, source_sha, prompt)
        baseline_new_calls = backend.new_calls - calls_before
        original = {**original, "document_id": document_id, "original_sha256": source_sha}
        normalized = (original.get("parsed") or {}).get("normalized")
        candidates = candidate_pool(source, context, normalized, run_dir / "copies", estimated_seconds) if normalized is not None else []
        result = run_cover(source, original, context, candidates, backend, prompt, budget,
                           run_dir / "selection.json", policy=policy)
        result["original_inference"] = {"record_id": original["record_id"], "new_calls_this_process": baseline_new_calls,
                                        "historical_seconds": original["latency_ms"] / 1000,
                                        "excluded_from_followup_budget": True}
        write_json(run_dir / "result.json", result)
        return result
