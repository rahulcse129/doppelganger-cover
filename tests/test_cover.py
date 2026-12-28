"""CPU unit readers are invented fixtures in pytest temp storage, never GPU evidence."""

from dataclasses import replace
import json
from pathlib import Path

import pytest

from scripts.operator_diagnostics import synthetic_context
from src.cover import Budget, Candidate, candidate_pool, run_cover, verify_document
from src.dataset import LAYOUTS, render_document
from src.normalization import parse_output
from src.phase1 import SetupError, canonical, digest
from src.policy import CalibratedPolicy
from src.shared_inference import SharedInference


@pytest.fixture
def case(tmp_path):
    image, annotation = render_document(LAYOUTS[0], 20261225, 0)
    annotation["sha256"] = digest(image)
    source = tmp_path / "original.png"
    source.write_bytes(image)
    context = synthetic_context(annotation)
    raw = json.dumps(annotation["truth"])
    original = {"document_id": "unit-only", "origin": "live_patram", "record_id": "unit-only-baseline",
                "original_sha256": digest(image), "raw_output": raw, "parsed": parse_output(raw), "error": None}
    pool = candidate_pool(source, context, original["parsed"]["normalized"], tmp_path / "copies")
    assert all(c.transform.validity == "valid" for c in pool)
    return source, context, original, pool


class UnitOnlyReader:
    """No model: returns invented expected answers for budget/state-machine tests."""
    def __init__(self, pool, original, latency_ms=1000, raw=None, timed_out=False, fail_field=None):
        self.responses, self.calls = {}, 0
        self.latency_ms, self.raw, self.timed_out = latency_ms, raw, timed_out
        self.responses[original["original_sha256"]] = original["raw_output"]
        for candidate in pool:
            values = dict(original["parsed"]["normalized"])
            for relation in candidate.transform.relations:
                values[relation.field_id] = relation.expected_value
            if fail_field:
                values[fail_field] = "UNIT-INCORRECT"
            self.responses[candidate.transform.transformed_sha256] = json.dumps(values)

    def extract(self, path, prompt):
        self.calls += 1
        return {"raw_output": self.raw if self.raw is not None else self.responses[digest(Path(path).read_bytes())],
                "latency_ms": self.latency_ms, "timed_out": self.timed_out}


def backend_for(tmp_path, reader, mode="live"):
    return SharedInference(tmp_path / "records", {"prompt_sha256": digest(b"unit prompt"), "model": "UNIT_ONLY"},
                           lambda: reader, mode=mode)


def run(case, tmp_path, backend, budget=Budget(), **kwargs):
    source, context, original, pool = case
    return run_cover(source, original, context, pool, backend, "unit prompt", budget, tmp_path / "journal.json", **kwargs)


def policy_for(backend, threshold=1):
    return CalibratedPolicy(threshold=threshold, threshold_source="calibration", frozen=True,
                            calibration_manifest_sha256="a"*64, inference_identity_sha256=backend.identity_sha256,
                            risk_version="heuristic.v1")


@pytest.mark.parametrize("max_tests", [0, 1, 2])
def test_call_budget_and_shared_schema_relations(case, tmp_path, max_tests):
    reader = UnitOnlyReader(case[3], case[2])
    backend = backend_for(tmp_path, reader)
    result = run(case, tmp_path, backend, Budget(max_tests, 100))
    assert reader.calls == result["budget"]["unique_selected_reads"] == max_tests
    assert result["budget"]["estimated_seconds_charged"] == 50 * max_tests
    assert all(len(test["evaluations"][0]["relations"]) == 9 for test in result["tests"])
    assert all(field["released_value"] is None for field in result["fields"].values())
    assert result["original_normalized"] == case[2]["parsed"]["normalized"]


def test_insufficient_seconds_never_calls_reader(case, tmp_path):
    backend = backend_for(tmp_path, None)
    backend.reader_factory = lambda: pytest.fail("No model may load")
    result = run(case, tmp_path, backend, Budget(2, 49.99))
    assert result["stop_reason"] == "INSUFFICIENT_SECONDS"
    assert result["budget"]["new_calls_this_process"] == 0


@pytest.mark.parametrize("latency,stop", [(120000, "ACTUAL_SECONDS_OVERRUN"), (70000, "INSUFFICIENT_SECONDS")])
def test_actual_time_changes_remaining_budget_and_is_disclosed(case, tmp_path, latency, stop):
    reader = UnitOnlyReader(case[3], case[2], latency_ms=latency)
    result = run(case, tmp_path, backend_for(tmp_path, reader))
    assert reader.calls == 1 and result["stop_reason"] == stop
    assert result["budget"]["actual_seconds_overrun"] == (latency > 100000)


def test_same_image_multiple_tests_is_one_inference_and_one_risk_discount(case, tmp_path):
    source, context, original, pool = case
    first = pool[0]
    duplicate = Candidate(replace(first.transform, test_id="unit-second-test-same-image"), 50)
    selected = [first, duplicate]
    reader = UnitOnlyReader(selected, original)
    result = run((source, context, original, selected), tmp_path, backend_for(tmp_path, reader))
    assert reader.calls == result["budget"]["unique_selected_reads"] == 1
    assert len(result["tests"][0]["evaluations"]) == 2
    assert all(risk["passed"] == 1 for risk in result["risks"].values())


def test_replay_reselects_identically_without_loading_or_unselected_reads(case, tmp_path):
    reader = UnitOnlyReader(case[3], case[2])
    live = run(case, tmp_path, backend_for(tmp_path, reader))
    replay_backend = backend_for(tmp_path, reader, "replay")
    replay_backend.reader_factory = lambda: pytest.fail("Replay loaded reader")
    allowed = {test["image_sha256"] for test in live["tests"]}
    lookup = replay_backend.lookup
    def selected_lookup(image_sha):
        assert image_sha in allowed, "Unselected response read"
        return lookup(image_sha)
    replay_backend.lookup = selected_lookup
    # Reorder candidates; tie-break and request identity remain deterministic.
    replay = run((*case[:3], list(reversed(case[3]))), tmp_path, replay_backend)
    assert live["tests"] == replay["tests"] and live["fields"] == replay["fields"]
    assert live["trace"] == replay["trace"]
    assert replay["budget"]["new_calls_this_process"] == 0
    assert replay["budget"]["cache_hits_this_process"] == 2
    assert replay["budget"]["unique_selected_reads"] == 2
    assert live["budget"]["historical_measured_seconds"] == replay["budget"]["historical_measured_seconds"]


@pytest.mark.parametrize("raw,timeout,error", [("bad JSON", False, "INVALID_JSON"), (None, True, "TIMEOUT")])
def test_parse_failure_or_timeout_charged_without_coverage_or_release(case, tmp_path, raw, timeout, error):
    reader = UnitOnlyReader(case[3], case[2], raw=raw, timed_out=timeout)
    backend = backend_for(tmp_path, reader)
    result = run(case, tmp_path, backend, policy=policy_for(backend))
    assert reader.calls == 1
    assert result["errors"] == [error] and result["coverage"] == []
    assert all(field["status"] == "review" for field in result["fields"].values())
    assert all(relation["outcome"] == "not_evaluated" for relation in result["tests"][0]["evaluations"][0]["relations"])


def test_failed_relation_stays_failed_and_never_replaces_original(case, tmp_path):
    reader = UnitOnlyReader(case[3], case[2], fail_field="invoice_number")
    backend = backend_for(tmp_path, reader)
    result = run(case, tmp_path, backend, policy=policy_for(backend))
    decision = result["fields"]["invoice_number"]
    assert decision["normalized_value"] == case[2]["parsed"]["normalized"]["invoice_number"]
    assert decision["status"] == "review" and result["risks"]["invoice_number"]["score"] == 1
    assert any(field["status"] == "accepted" for field in result["fields"].values())
    assert all(field["released_value"] in (None, case[2]["parsed"]["normalized"][name]) for name, field in result["fields"].items())


def test_no_eligible_tests_and_unknown_localization_skip(case, tmp_path):
    source, context, original, pool = case
    data = context.model_dump(mode="json")
    for value in data["fields"].values():
        value["validated"] = False
    context = context.model_validate(data)
    pool = candidate_pool(source, context, original["parsed"]["normalized"], tmp_path / "unknown-copies")
    result = run((source, context, original, pool), tmp_path, backend_for(tmp_path, None))
    assert result["stop_reason"] == "NO_ELIGIBLE_TEST" and len(result["skip_reasons"]) == 3
    assert result["budget"]["unique_selected_reads"] == 0


def test_interrupted_attempt_cannot_be_automatically_retried(case, tmp_path):
    backend = backend_for(tmp_path, None)
    def interrupt():
        raise SetupError("UNIT_INTERRUPTION", "Unit-only loader failed after reservation")
    backend.reader_factory = interrupt
    with pytest.raises(SetupError, match="Unit-only loader"):
        run(case, tmp_path, backend)
    backend.reader_factory = lambda: pytest.fail("An uncertain call was repeated")
    with pytest.raises(SetupError, match="automatic retry is blocked"):
        run(case, tmp_path, backend)


def test_cache_tampering_detected_even_after_recomputing_envelope(case, tmp_path):
    reader = UnitOnlyReader(case[3], case[2])
    backend = backend_for(tmp_path, reader)
    result = run(case, tmp_path, backend, Budget(1, 100))
    key = result["tests"][0]["cache_key"]
    path = tmp_path / "records" / (key + ".json")
    envelope = json.loads(path.read_text())
    envelope["payload"]["parsed"]["normalized"]["invoice_number"] = "TAMPERED"
    envelope["payload_sha256"] = digest(canonical(envelope["payload"]))
    path.write_text(json.dumps(envelope))
    with pytest.raises(SetupError, match="changed or mismatched"):
        run(case, tmp_path, backend, Budget(1, 100))


def test_changed_budget_or_missing_replay_journal_refuses_new_calls(case, tmp_path):
    backend = backend_for(tmp_path, UnitOnlyReader(case[3], case[2]))
    run(case, tmp_path, backend, Budget(1, 100))
    with pytest.raises(SetupError, match="Existing scheduler journal differs"):
        run(case, tmp_path, backend, Budget(2, 100))
    (tmp_path / "journal.json").unlink()
    with pytest.raises(SetupError, match="original selection journal"):
        run(case, tmp_path, backend_for(tmp_path, None, "replay"))


def test_changed_copy_and_original_cannot_be_evidence(case, tmp_path):
    source, context, original, pool = case
    Path(pool[0].transform.transformed_path).write_bytes(b"unit damaged image")
    result = run(case, tmp_path, backend_for(tmp_path, UnitOnlyReader(pool[1:], original)), Budget(1, 100))
    assert any(item["reason"] == "CANDIDATE_COPY_OR_MASK_INVALID" for item in result["skip_reasons"])
    source.write_bytes(b"changed original")
    with pytest.raises(SetupError, match="Original source"):
        run(case, tmp_path, backend_for(tmp_path, None))


def test_original_invalid_json_and_native_null_fail_closed(case, tmp_path):
    source, context, original, pool = case
    original = {**original, "raw_output": "invalid", "parsed": parse_output("invalid"), "error": "INVALID_JSON"}
    result = run((source, context, original, pool), tmp_path, backend_for(tmp_path, None))
    assert result["stop_reason"] == "ORIGINAL_INFERENCE_FAILED"
    assert all(field["status"] == "abstain" for field in result["fields"].values())


def test_native_null_is_preserved_with_a_calibrated_policy(case, tmp_path):
    source, context, original, _ = case
    values = dict(original["parsed"]["normalized"], supplier=None)
    raw = json.dumps(values)
    original = {**original, "raw_output": raw, "parsed": parse_output(raw)}
    pool = candidate_pool(source, context, values, tmp_path / "null-copies")
    backend = backend_for(tmp_path, UnitOnlyReader(pool, original))
    result = run((source, context, original, pool), tmp_path, backend, Budget(1, 100), policy=policy_for(backend))
    assert result["fields"]["supplier"]["status"] == "abstain"
    assert result["fields"]["supplier"]["normalized_value"] is None


@pytest.mark.parametrize("count,seconds", [(-1, 100), (True, 100), (1, -1), (1, float("nan")), (1, float("inf"))])
def test_invalid_budgets_rejected(count, seconds):
    with pytest.raises(ValueError):
        Budget(count, seconds)


def test_policy_cannot_be_borrowed_from_another_inference_identity(case, tmp_path):
    backend = backend_for(tmp_path, None)
    wrong = policy_for(backend).model_copy(update={"inference_identity_sha256": "b"*64})
    with pytest.raises(SetupError, match="Calibration receipt does not match"):
        run(case, tmp_path, backend, policy=wrong)


def test_equal_scores_use_stable_id_and_lower_cost_wins(case, tmp_path):
    source, context, original, pool = case
    reader = UnitOnlyReader(pool, original)
    result = run(case, tmp_path, backend_for(tmp_path, reader), Budget(1, 100))
    assert result["tests"][0]["test_ids"] == [min(c.transform.test_id for c in pool)]
    expensive = min(pool, key=lambda c: c.transform.test_id)
    cheaper = max(pool, key=lambda c: c.transform.test_id)
    varied = [Candidate(expensive.transform, 50), Candidate(cheaper.transform, 10)]
    other = tmp_path / "cost-run"
    result = run((source, context, original, varied), other, backend_for(other, reader), Budget(1, 100))
    assert result["tests"][0]["test_ids"] == [cheaper.transform.test_id]


def test_read_cache_reused_across_different_scheduler_budgets(case, tmp_path):
    reader = UnitOnlyReader(case[3], case[2])
    backend = backend_for(tmp_path, reader)
    first = run(case, tmp_path, backend, Budget(1, 100))
    second = run(case, tmp_path / "other-budget", backend, Budget(1, 50))
    assert reader.calls == 1 and second["budget"]["cache_hits_this_process"] == 1
    assert first["tests"] == second["tests"]


def test_replay_can_move_artifact_paths_without_changing_selection(case, tmp_path):
    source, context, original, pool = case
    reader = UnitOnlyReader(pool, original)
    first = run(case, tmp_path, backend_for(tmp_path, reader), Budget(1, 100))
    moved = candidate_pool(source, context, original["parsed"]["normalized"], tmp_path / "moved-copies")
    second = run((source, context, original, moved), tmp_path, backend_for(tmp_path, None, "replay"), Budget(1, 100))
    assert first["tests"] == second["tests"]
    assert second["budget"]["new_calls_this_process"] == 0


def test_complete_original_to_decision_pipeline_excludes_baseline_from_cap(case, tmp_path):
    source, context, original, pool = case
    reader = UnitOnlyReader(pool, original)
    backend = backend_for(tmp_path, reader)
    result = verify_document("unit-document", source, context, backend, "unit prompt", Budget(2, 100), tmp_path / "job")
    assert reader.calls == 3 and result["budget"]["unique_selected_reads"] == 2
    assert result["original_inference"]["new_calls_this_process"] == 1
    assert result["budget"]["new_calls_this_process"] == 2
    replay = verify_document("unit-document", source, context, backend_for(tmp_path, None, "replay"),
                             "unit prompt", Budget(2, 100), tmp_path / "job")
    assert replay["original_inference"]["new_calls_this_process"] == 0
    assert replay["tests"] == result["tests"] and replay["fields"] == result["fields"]
