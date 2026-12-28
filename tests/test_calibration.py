"""Phase 6 CPU checks; invented answers are never saved model evidence."""

import ast
from io import BytesIO
import json

import pytest

from scripts.build_calibration_colab import ROOT, build_notebook, bundle_source, restore_local_assets
from scripts.calibration_run import load_inputs
from src.calibration import choose_operating_point
from src.metrics import aggregate, bootstrap_documents, document_counts
from src.normalization import parse_output
from src.schema import FieldDecision
import zipfile
from pathlib import Path
from types import SimpleNamespace


def example(absent=False, invalid=False, wrong=False):
    truth = dict(invoice_number="UNIT", invoice_date="2026-12-28", supplier="Unit Supply",
                 quantity="1", unit_rate="10", subtotal="10", tax_rate="5", tax_amount="0.5", total="10.5")
    if absent:
        truth["supplier"] = None
    observed = {**truth, "total": "11"} if wrong else truth
    raw = "invalid" if invalid else json.dumps(observed)
    parsed = parse_output(raw)
    normalized = parsed["normalized"]
    decisions = {}
    for name in truth:
        value = normalized[name] if normalized else None
        decisions[name] = FieldDecision(raw_value=value, normalized_value=value,
            answerability="supported" if value is not None else "unknown", region=None,
            risk=0.1, status="accepted" if value is not None else "abstain",
            reasons=["UNIT_FIXTURE"], test_ids=[]).model_dump(mode="json")
    result = {"document_id":"unit", "original_sha256":"a"*64,"original_raw_output":raw,
              "original_normalized":normalized,"fields":decisions,"tests":[],
              "budget":{"unique_selected_reads":0,"historical_measured_seconds":0}}
    label = {"document_id":"unit","sha256":"a"*64,"truth":truth,
             "answerability":{name:"absent" if value is None else "supported" for name,value in truth.items()}}
    return result,label


def test_metric_denominators_with_one_incorrect_accepted_original():
    result,label = example(wrong=True)
    report = aggregate([document_counts(result,label)])
    assert report["counts"]["fields"] == 9
    assert report["metrics"]["normalized_exact_match"]["value"] == 8/9
    assert report["metrics"]["selective_risk"]["value"] == 1/9
    assert report["metrics"]["silent_error_rate"]["value"] == 1/9
    assert report["metrics"]["error_detection_recall"]["value"] == 0


def test_native_absent_null_and_undefined_denominators():
    result,label = example(absent=True)
    report = aggregate([document_counts(result,label,["valid","invalid","ineligible"])])
    assert report["counts"]["correct_original"] == 9
    assert report["metrics"]["coverage"]["value"] == 8/9
    assert report["metrics"]["absent_field_hallucination_rate"]["value"] == 0
    assert report["metrics"]["error_detection_recall"]["value"] is None
    assert report["metrics"]["invalid_test_rate"]["value"] == .5
    assert report["counts"]["ineligible_tests"] == 1


def test_invalid_json_is_not_removed_or_credited_as_native_null():
    result,label = example(absent=True,invalid=True)
    report = aggregate([document_counts(result,label)])
    assert report["counts"]["fields"] == report["counts"]["incorrect_original"] == 9
    assert report["counts"]["parse_failures"] == 1
    assert report["metrics"]["selective_risk"]["value"] is None
    assert report["metrics"]["absent_field_hallucination_rate"]["value"] is None
    assert report["counts"]["unobserved_absent_fields"] == 1


def test_metric_rejects_changed_original_or_release():
    result,label = example()
    result["fields"]["total"]["released_value"] = "CORRECTED"
    with pytest.raises(ValueError, match="changed the original"):
        document_counts(result,label)


def test_bootstrap_is_deterministic_and_samples_documents():
    a,b = example(),example(wrong=True)
    counts = [document_counts(*a),document_counts(*b)]
    first = bootstrap_documents(counts,samples=80,seed=3)
    assert first == bootstrap_documents(counts,samples=80,seed=3)
    assert first["unit"] == "document"
    assert first["intervals"]["coverage"]["low"] == 1
    assert first["intervals"]["error_detection_recall"]["defined_samples"] < 80


def point(tests,threshold,accepted,errors,cost):
    return {"max_tests":tests,"threshold":threshold,"summary":aggregate([
        {"fields":100,"documents":1,"accepted":accepted,"incorrect_accepted":errors,"followup_milliseconds":cost}])}


def test_selector_prefers_lowest_cost_meeting_targets_and_rejects_unsafe_point():
    points = [point(2,.5,90,0,100),point(1,.3,80,0,50),point(1,1,95,5,50)]
    selected = choose_operating_point(points,empirical_risk_cap=.02,target_coverage=.8,minimum_accepted=30)
    assert selected["selected"] == points[1] and selected["coverage_target_met"]


def test_selector_reports_coverage_shortfall_and_no_feasible_policy():
    selected = choose_operating_point([point(1,.2,60,0,50)],empirical_risk_cap=.02,target_coverage=.8,minimum_accepted=30)
    assert not selected["coverage_target_met"] and selected["selected"] is not None
    blocked = choose_operating_point([point(0,0,0,0,0)],empirical_risk_cap=.02,target_coverage=.8,minimum_accepted=30)
    assert blocked["status"] == "no_feasible_policy" and blocked["selected"] is None


def test_calibration_notebook_current_and_cells_compile():
    notebook = build_notebook()
    assert json.loads((ROOT/"notebooks/phase6_colab.ipynb").read_text()) == notebook
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
            assert cell["outputs"] == []


def test_bundle_excludes_truth_and_heldout_and_contains_only_calibration_plus_practice():
    with zipfile.ZipFile(BytesIO(bundle_source())) as archive:
        images = [name for name in archive.namelist() if name.endswith(".png")]
        assert len(images) == 31
        assert all(name.startswith("data/phase6-calibration/") for name in images)
        assert not any("truth.jsonl" in name or "/held_out/" in name or name.startswith(("results/",".env","models/")) for name in archive.namelist())
    restore_local_assets()
    _,inputs,practice = load_inputs(ROOT/"configs/calibration.manifest.json",ROOT/"data/phase6-calibration")
    assert len(inputs) == 30 and len({row[0]["template_family"] for row in inputs}) == 3
    assert practice[2].mode == "runtime"
    assert all(not field.regions and not field.validated for field in practice[2].fields.values())


def test_collection_and_replay_with_unit_only_reader(tmp_path,monkeypatch):
    import src.calibration_session as session
    import src.patram as patram
    from scripts.calibration_run import execute
    restore_local_assets()
    class UnitOnlyReader:
        calls = 0
        def __init__(self,*args):
            pass
        def load(self):
            return {"gpu":"UNIT_ONLY_NO_MODEL","precision":"4bit","compute_dtype":"unit",
                    "total_memory_bytes":1000,"cuda_version":"unit"}
        def extract(self,path,prompt):
            UnitOnlyReader.calls += 1
            result,_ = example()
            values = result["original_normalized"]
            audit = Path(path).with_suffix(".json")
            if audit.exists() and Path(path).parent.name == "copies":
                for relation in json.loads(audit.read_text())["relations"]:
                    values[relation["field_id"]] = relation["expected_value"]
            return {"raw_output":json.dumps(values),"latency_ms":1,"timed_out":False}
    monkeypatch.setattr(patram,"PatramReader",UnitOnlyReader)
    monkeypatch.setattr(session,"preflight",lambda _: {"blockers":[]})
    monkeypatch.setattr(session,"prepare_reviewed_model",lambda *args: None)
    args = SimpleNamespace(mode="live",settings=ROOT/"configs/phase6.json",manifest=ROOT/"configs/calibration.manifest.json",
        data_root=ROOT/"data/phase6-calibration",config=ROOT/"configs/phase3.json",run_dir=tmp_path/"unit-run",
        cache_dir=tmp_path/"cache",review_receipt=ROOT/"configs/patram.source-review.json")
    assert execute(args) == 0
    live = json.loads((args.run_dir/"calibration_summary.json").read_text())
    assert live["completed_documents"] == 30 and live["practice_completed"]
    assert live["new_warmup_calls"] == 1
    assert UnitOnlyReader.calls == live["new_calls_this_process"]+1
    practice = json.loads((args.run_dir/"practice/result.json").read_text())
    assert practice["budget"]["unique_selected_reads"] == 0
    assert all(field["status"] != "accepted" for field in practice["fields"].values())
    monkeypatch.setattr(UnitOnlyReader,"load",lambda _: pytest.fail("Replay loaded model"))
    args.mode = "replay"
    assert execute(args) == 0
    replay = json.loads((args.run_dir/"replay_summary.json").read_text())
    assert replay["new_calls_this_process"] == replay["new_warmup_calls"] == 0
    assert not replay["model_loaded_this_process"]
