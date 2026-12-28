"""Phase 7 controls use labelled CPU unit readers only; no invented benchmark results."""

import ast
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

from scripts.build_final_colab import ROOT,build_notebook,bundle_source,restore_local_assets
from scripts.final_eval import execute,load_inputs,self_check_prompt,verify_frozen
from scripts.operator_diagnostics import synthetic_context
from src.calibration import PlanningReplay
from src.cover import Budget,candidate_pool
from src.dataset import LAYOUTS,render_document
from src.final_methods import direct_result,ordered_comparison,reserved_read
from src.normalization import parse_output
from src.phase1 import SetupError,digest
from src.policy import CalibratedPolicy
from src.shared_inference import SharedInference


@pytest.fixture
def case(tmp_path):
    image,annotation=render_document(LAYOUTS[0],20261225,0)
    annotation["sha256"]=digest(image)
    source=tmp_path/"original.png"; source.write_bytes(image)
    context=synthetic_context(annotation)
    raw=json.dumps(annotation["truth"])
    original={"document_id":"unit","record_id":"UNIT_ONLY","origin":"live_patram","original_sha256":digest(image),
              "raw_output":raw,"parsed":parse_output(raw),"error":None,"latency_ms":1000}
    pool=candidate_pool(source,context,original["parsed"]["normalized"],tmp_path/"copies")
    identity={"prompt_sha256":digest(b"unit prompt"),"model":"UNIT_ONLY"}
    class UnitReader:
        def extract(self,path,prompt):
            transform=next(c.transform for c in pool if c.transform.transformed_sha256==digest(Path(path).read_bytes()))
            values=dict(original["parsed"]["normalized"])
            for relation in transform.relations:
                values[relation.field_id]=relation.expected_value
            return {"raw_output":json.dumps(values),"latency_ms":1000,"timed_out":False}
    backend=SharedInference(tmp_path/"records",identity,lambda:UnitReader())
    for candidate in pool:
        backend.infer(candidate.transform.transformed_path,candidate.transform.transformed_sha256,"unit prompt")
    policy=CalibratedPolicy(threshold=.25,threshold_source="calibration",frozen=True,
        calibration_manifest_sha256="b"*64,inference_identity_sha256=backend.identity_sha256,risk_version="heuristic.v1")
    return source,context,original,pool,identity,policy


@pytest.mark.parametrize("method,expected",[("fixed_order",1),("random",1),("exhaustive",3)])
def test_comparisons_share_frozen_policy_and_charge_historical_cost(case,tmp_path,method,expected):
    source,context,original,pool,identity,policy=case
    planner=PlanningReplay(tmp_path/"records",identity)
    result=ordered_comparison(source,original,context,pool,planner,"unit prompt",Budget(1,50),policy,method,
                             seed=20261225,fixed_order=["value_swap","evidence_drop","distractor_shift"])
    assert result["budget"]["unique_selected_reads"]==expected
    assert planner.new_calls==0 and len(planner.requested_images)==expected
    assert result["original_normalized"]==original["parsed"]["normalized"]
    assert all(f["released_value"] in (None,original["parsed"]["normalized"][k]) for k,f in result["fields"].items())


def test_seeded_random_order_is_independent_of_input_order(case,tmp_path):
    source,context,original,pool,identity,policy=case
    def run(items):
        return ordered_comparison(source,original,context,items,PlanningReplay(tmp_path/"records",identity),"unit prompt",
            Budget(1,50),policy,"random",seed=20261225,fixed_order=["value_swap","evidence_drop","distractor_shift"])
    assert run(pool)==run(list(reversed(pool)))


def test_fixed_order_selects_value_swap_and_insufficient_budget_reads_nothing(case,tmp_path):
    source,context,original,pool,identity,policy=case
    planner=PlanningReplay(tmp_path/"records",identity)
    result=ordered_comparison(source,original,context,pool,planner,"unit prompt",Budget(1,49),policy,"fixed_order",
        seed=1,fixed_order=["value_swap","evidence_drop","distractor_shift"])
    assert not planner.requested_images and result["stop_reason"]=="INSUFFICIENT_SECONDS"
    result=ordered_comparison(source,original,context,pool,planner,"unit prompt",Budget(1,50),policy,"fixed_order",
        seed=1,fixed_order=["value_swap","evidence_drop","distractor_shift"])
    assert result["tests"][0]["test_ids"]==[pool[0].transform.test_id]


def test_direct_methods_preserve_native_null_and_failed_parse(case):
    original=case[2]
    values=dict(original["parsed"]["normalized"],supplier=None)
    raw=json.dumps(values)
    result=direct_result({**original,"raw_output":raw,"parsed":parse_output(raw)},"self_check",baseline_seconds=5)
    assert result["fields"]["supplier"]["status"]=="abstain"
    assert result["original_inference"]["historical_seconds"]==5
    result=direct_result({**original,"raw_output":"invalid","parsed":parse_output("invalid"),"error":"INVALID_JSON"},"vanilla")
    assert all(f["status"]=="abstain" for f in result["fields"].values())


def test_self_check_prompt_marks_previous_output_unverified():
    prompt=self_check_prompt("BASE",Path("prompts/self_check.v1.txt").read_text(),"UNIT_PREVIOUS")
    assert prompt.startswith("BASE\n") and "UNIT_PREVIOUS" in prompt and "unverified model answer" in prompt


def test_missing_replay_reservation_cannot_start_a_read(case,tmp_path):
    _,_,_,pool,identity,_=case
    backend=SharedInference(tmp_path/"records",identity,mode="replay")
    t=pool[0].transform
    with pytest.raises(SetupError,match="reservation is missing"):
        reserved_read(backend,t.transformed_path,t.transformed_sha256,"unit prompt",tmp_path/"missing.json")


def test_notebook_current_split_isolated_and_cells_compile():
    notebook=build_notebook()
    assert json.loads((ROOT/"notebooks/phase7_colab.ipynb").read_text())==notebook
    for cell in notebook["cells"]:
        if cell["cell_type"]=="code":
            ast.parse("".join(cell["source"]))
            assert not cell["outputs"]
    with zipfile.ZipFile(BytesIO(bundle_source())) as archive:
        images=[n for n in archive.namelist() if n.endswith(".png")]
        assert len(images)==50 and all(n.startswith("data/phase7-heldout/images/") for n in images)
        assert not any("truth.jsonl" in n or n.startswith(("results/",".env","models/")) for n in archive.namelist())
    restore_local_assets()
    _,inputs=load_inputs(ROOT/"configs/heldout.manifest.json",ROOT/"data/phase7-heldout")
    assert len(inputs)==50 and len({r[0]["template_family"] for r in inputs})==5
    _,policy,_=verify_frozen()
    assert policy.threshold==.25


def test_full_live_resume_replay_with_unit_reader(tmp_path,monkeypatch):
    import src.calibration_session as sessions
    import src.patram as patram
    restore_local_assets()
    runtime=json.loads((ROOT/"configs/phase7.runtime.json").read_text())["identity"]
    # Explicitly simulated runtime identity in temporary CPU test storage only.
    class UnitReader:
        calls=0
        def __init__(self,*args): pass
        def load(self): return {k:v for k,v in runtime.items() if k!="environment"}
        def extract(self,path,prompt):
            UnitReader.calls+=1
            values=dict(invoice_number="UNIT",invoice_date="2026-12-28",supplier="Unit Supply",quantity="1",
                        unit_rate="10",subtotal="10",tax_rate="5",tax_amount="0.5",total="10.5")
            audit=Path(path).with_suffix(".json")
            if audit.exists() and Path(path).parent.name=="copies":
                for relation in json.loads(audit.read_text())["relations"]:
                    values[relation["field_id"]]=relation["expected_value"]
            return {"raw_output":json.dumps(values),"latency_ms":1,"timed_out":False}
    monkeypatch.setattr(patram,"PatramReader",UnitReader)
    monkeypatch.setattr(sessions,"preflight",lambda _: {"blockers":[]})
    monkeypatch.setattr(sessions,"prepare_reviewed_model",lambda *args:None)
    monkeypatch.setattr(sessions,"environment_record",lambda:runtime["environment"])
    args=SimpleNamespace(mode="live",manifest=ROOT/"configs/heldout.manifest.json",data_root=ROOT/"data/phase7-heldout",
                         run_dir=tmp_path/"unit-final",cache_dir=tmp_path/"cache")
    assert execute(args)==0
    summary=json.loads((args.run_dir/"final_summary.json").read_text())
    assert summary["completed_documents"]==50 and summary["new_self_check_calls"]==50
    assert UnitReader.calls==summary["new_base_and_transform_calls"]+summary["new_self_check_calls"]+1
    original_calls=UnitReader.calls
    monkeypatch.setattr(UnitReader,"load",lambda _:pytest.fail("Replay loaded model"))
    args.mode="replay"
    assert execute(args)==0 and UnitReader.calls==original_calls
    replay=json.loads((args.run_dir/"replay_summary.json").read_text())
    assert replay["new_base_and_transform_calls"]==replay["new_self_check_calls"]==replay["new_warmup_calls"]==0
    assert not replay["model_loaded_this_process"]


def test_method_audit_comparison_ignores_only_process_counters():
    from scripts.evaluate_final import compare_result
    actual={"fields":{"unit":"value"},"budget":{"unique_selected_reads":1,"new_calls_this_process":0},
            "original_inference":{"historical_seconds":2}}
    saved={"fields":{"unit":"value"},"budget":{"unique_selected_reads":1,"new_calls_this_process":9},
           "original_inference":{"historical_seconds":2,"new_calls_this_process":1}}
    compare_result(actual,saved)
    saved["budget"]["unique_selected_reads"]=2
    with pytest.raises(ValueError,match="budget differs"):
        compare_result(actual,saved)


def test_plot_outputs_are_standalone_artifacts_in_unit_temp_storage(tmp_path):
    pytest.importorskip("matplotlib")
    from scripts.evaluate_final import write_plots
    write_plots({"UNIT_CURVE":[{"coverage":.5,"selective_risk":0.0}]},
                {"UNIT_METHOD":{"metrics":{"selective_risk":{"value":0.0}},
                                "counts":{"baseline_milliseconds":1000,"followup_milliseconds":2000}}},tmp_path)
    for name in ("risk_coverage.png","risk_coverage.svg","cost_risk.png","cost_risk.svg"):
        assert (tmp_path/name).stat().st_size>100
