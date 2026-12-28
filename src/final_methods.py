"""Additive Phase 7 comparisons. The frozen COVER engine and release logic are unchanged."""

from collections import defaultdict
import json
from pathlib import Path
import random

from src.cover import _verify_copy
from src.normalization import parse_output
from src.oracle import evaluate
from src.phase1 import SetupError, canonical, digest, write_json
from src.policy import decide
from src.risk import initial_risk, update_risk
from src.schema import FieldDecision, FieldId


def reserved_read(backend, image_path, image_sha, prompt, reservation_path):
    path = Path(reservation_path)
    request = {"image_sha256":image_sha,"identity_sha256":backend.identity_sha256}
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != request:
            raise SetupError("RUN_CONFIG_CHANGED","Reserved image/inference identity changed")
        if backend.lookup(image_sha) is None:
            raise SetupError("INDETERMINATE_ATTEMPT","Reserved read has no saved response; no automatic retry")
    elif backend.mode == "replay":
        raise SetupError("CACHE_MISS","Original read reservation is missing")
    else:
        write_json(path,request)
    return backend.infer(image_path,image_sha,prompt)


def direct_result(original, method, *, baseline_seconds=None):
    """Vanilla/self-check release non-null normalized reader outputs, without verification."""
    parsed = original.get("parsed") or parse_output(original.get("raw_output"))
    values = parsed.get("normalized") or {field.value:None for field in FieldId}
    try:
        raw_values = json.loads(original.get("raw_output") or "{}")
        if not isinstance(raw_values,dict):
            raw_values = {}
    except (ValueError,TypeError):
        raw_values = {}
    fields = {}
    for field in FieldId:
        value = values[field.value]
        accepted = value is not None and not original.get("error") and field.value not in parsed["field_errors"]
        raw = raw_values.get(field.value)
        fields[field.value] = FieldDecision(raw_value=str(raw) if raw is not None else None,normalized_value=value,
            answerability="supported" if value is not None else "unknown",region=None,
            risk=1.0,status="accepted" if accepted else "review" if value is not None else "abstain",
            reasons=[method.upper()+"_UNVERIFIED_READER_OUTPUT","RISK_IS_NOT_A_CALIBRATED_PROBABILITY"],
            test_ids=[]).model_dump(mode="json")
    return {"audit_version":"final.comparison.v1","method":method,"document_id":original["document_id"],
            "original_sha256":original["original_sha256"],"original_record_id":original["record_id"],
            "original_raw_output":original.get("raw_output"),"original_normalized":parsed.get("normalized"),
            "fields":fields,"tests":[],"errors":[original["error"]] if original.get("error") else [],
            "evidence_mode":"unverified_direct_reader","stop_reason":"DIRECT_READ_COMPLETE",
            "budget":{"unique_selected_reads":int(method=="self_check"),
                      "historical_measured_seconds":original["latency_ms"]/1000 if method=="self_check" else 0},
            "original_inference":{"historical_seconds":baseline_seconds if baseline_seconds is not None else original["latency_ms"]/1000},
            "inference_record_id":original["record_id"]}


def ordered_comparison(source, original, context, pool, backend, prompt, budget, policy, method,
                       *, seed, fixed_order):
    """Read only selected cache records, in an order chosen without their contents."""
    if method not in {"fixed_order","random","exhaustive"}:
        raise ValueError("Unsupported ordered method")
    if backend.mode != "planning_replay":
        raise ValueError("Comparison replay must be strictly cache-only")
    if policy.inference_identity_sha256 != backend.identity_sha256:
        raise SetupError("POLICY_MISMATCH","Frozen policy differs from the reader identity")
    sha = digest(Path(source).read_bytes())
    if sha != original["original_sha256"] or sha != context.original_sha256:
        raise SetupError("INPUT_CHANGED","Original source differs")
    parsed = original.get("parsed") or parse_output(original.get("raw_output"))
    if original.get("raw_output") is not None and parsed != parse_output(original["raw_output"]):
        raise SetupError("INVALID_BASELINE","Original parse differs")
    groups = defaultdict(list)
    skips = []
    for candidate in pool:
        transform = candidate.transform
        if transform.validity != "valid" or transform.original_sha256 != sha or transform.evidence_mode != context.mode or not _verify_copy(transform):
            skips.append({"test_id":transform.test_id,"reason":transform.reason,"validity":transform.validity})
        else:
            groups[transform.transformed_sha256].append(candidate)
    order = sorted(groups,key=lambda image:(min(fixed_order.index(c.transform.operator) for c in groups[image]),
                                             min(c.transform.test_id for c in groups[image])))
    if method == "random":
        order = sorted(groups,key=lambda image:min(c.transform.test_id for c in groups[image]))
        random.Random(seed+int(sha[:16],16)).shuffle(order)
    risks = initial_risk(parsed,context)
    field_tests = {field.value:set() for field in FieldId}
    selected, trace, coverage, errors = [], [], set(), []
    planned = measured = 0.0
    stop = "CANDIDATES_EXHAUSTED" if groups else "NO_ELIGIBLE_TEST"
    if original.get("error"):
        errors.append(original["error"])
        order = []
        stop = "ORIGINAL_INFERENCE_FAILED"
    for image in order:
        group = groups[image]
        cost = max(c.estimated_seconds for c in group)
        if method != "exhaustive":
            if measured > budget.max_estimated_seconds:
                stop = "ACTUAL_SECONDS_OVERRUN"
                break
            if len(selected) >= budget.max_tests:
                stop = "MAX_TESTS_REACHED"
                break
            if max(planned,measured)+cost > budget.max_estimated_seconds:
                stop = "INSUFFICIENT_SECONDS"
                break
        record = backend.infer(group[0].transform.transformed_path,image,prompt)
        planned += cost
        measured += record["latency_ms"]/1000
        evaluations, unique = [], {}
        for candidate in group:
            outcome = evaluate(candidate.transform,record["parsed"] if not record["error"] else {"error":record["error"]},record["record_id"])
            evaluations.append(outcome)
            for relation in outcome["relations"]:
                key = (relation["field_id"],relation["kind"])
                if key in unique and unique[key] != relation:
                    raise ValueError("Conflicting shared-image relations")
                unique[key] = relation
                field_tests[relation["field_id"]].add(candidate.transform.test_id)
        update_risk(risks,[value for key,value in unique.items() if key not in coverage or value["outcome"]=="fail"])
        coverage.update(key for key,value in unique.items() if value["outcome"] in {"pass","fail"})
        selected.append({"image_sha256":image,"test_ids":sorted(c.transform.test_id for c in group),
                         "estimated_seconds":cost,"inference_record_id":record["record_id"],"cache_key":record["cache_key"],
                         "latency_ms":record["latency_ms"],"error":record["error"],"evaluations":evaluations})
        trace.append({"selected":image,"planned_seconds":planned,"measured_seconds":measured})
        if record["error"]:
            errors.append(record["error"])
            stop = "FOLLOWUP_INFERENCE_FAILED"
            break
    if digest(Path(source).read_bytes()) != sha:
        raise SetupError("INPUT_CHANGED","Source changed during comparison")
    return {"audit_version":"final.comparison.v1","method":method,"document_id":original["document_id"],
            "original_record_id":original["record_id"],"original_sha256":sha,"original_raw_output":original.get("raw_output"),
            "original_normalized":parsed["normalized"],"evidence_mode":context.mode,
            "inference_identity_sha256":backend.identity_sha256,"fields":decide(original,context,risks,field_tests,policy=policy,fatal_errors=errors),
            "risks":risks,"tests":selected,"errors":errors,"skip_reasons":skips,"stop_reason":stop,
            "budget":{"max_tests":budget.max_tests if method!="exhaustive" else None,
                      "max_estimated_seconds":budget.max_estimated_seconds if method!="exhaustive" else None,
                      "unique_selected_reads":len(selected),"estimated_seconds_charged":planned,
                      "historical_measured_seconds":measured,"actual_seconds_overrun":method!="exhaustive" and measured>budget.max_estimated_seconds,
                      "baseline_excluded":True,"cache_hits_consume_logical_budget":True},
            "coverage":[list(key) for key in sorted(coverage)],"trace":trace,
            "original_inference":{"historical_seconds":original["latency_ms"]/1000},
            "passing_relations_do_not_prove_original_correctness":True}
