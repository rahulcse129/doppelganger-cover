"""Trusted held-out provenance/replay verification, then immutable-policy scoring."""

import argparse
from collections import Counter
from dataclasses import replace
import csv
import json
from pathlib import Path
import shutil
import tempfile

from scripts.build_final_colab import SUPPLEMENT_FILES,restore_local_assets
from scripts.final_eval import load_inputs,self_check_prompt,verify_frozen
from scripts.review_calibration import tree_hash
from scripts.review_cover_pilot import require,verify_construction
from src.baseline import source_fingerprint
from src.calibration import PlanningReplay,apply_threshold
from src.cover import Budget,candidate_pool,run_cover
from src.final_methods import direct_result,ordered_comparison
from src.metrics import aggregate,bootstrap_documents,document_counts
from src.normalization import parse_output
from src.phase1 import canonical,digest,load_inference_config,write_json
from src.shared_inference import SharedInference
from src.schema import Invoice


def compare_result(actual,saved):
    for key,value in actual.items():
        if key=="budget":
            for budget_key,budget_value in value.items():
                if budget_key not in {"new_calls_this_process","cache_hits_this_process"}:
                    require(saved[key][budget_key]==budget_value,"Method budget differs: "+budget_key)
        elif key=="original_inference":
            require(saved[key]["historical_seconds"]==value["historical_seconds"],"Original read cost differs")
        else:
            require(saved[key]==value,"Method replay differs: "+key)


def write_plots(curves,reports,output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,5))
    for name,points in curves.items():
        valid=[p for p in points if p["selective_risk"] is not None]
        if valid:
            ax.plot([p["coverage"] for p in valid],[p["selective_risk"] for p in valid],"o-",label=name)
    ax.set(xlabel="Accepted fields / all fields",ylabel="Incorrect accepted / accepted",title="Held-out diagnostic risk–coverage (no threshold retuning)")
    ax.legend(); ax.grid(alpha=.3); fig.tight_layout()
    for suffix in ("png","svg"): fig.savefig(output/("risk_coverage."+suffix))
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5))
    for name,report in reports.items():
        risk=report["metrics"]["selective_risk"]["value"]
        if risk is None: continue
        count=report["counts"]
        cost=(count.get("baseline_milliseconds",0)+count.get("followup_milliseconds",0))/1000
        ax.scatter(cost,risk); ax.annotate(name,(cost,risk),xytext=(4,5),textcoords="offset points")
    ax.set(xlabel="Historical reader seconds (baseline + method follow-ups)",ylabel="Incorrect accepted / accepted",title="Frozen operating points; compare coverage alongside cost")
    ax.grid(alpha=.3); fig.tight_layout()
    for suffix in ("png","svg"): fig.savefig(output/("cost_risk."+suffix))
    plt.close(fig)


def evaluate(root,dataset=Path("data/generated/morphbench-india-v1"),output=Path("results/phase7-scored")):
    root,output=Path(root),Path(output)
    experiment,policy,protocol=verify_frozen()
    restore_local_assets()
    freeze=json.loads(Path("configs/final.freeze.json").read_text())
    for name in set(freeze["source_sha256"])|set(SUPPLEMENT_FILES)|{"configs/final.yaml","configs/final.policy.json","configs/final.freeze.json","configs/phase7.protocol.json","configs/heldout.manifest.json"}:
        if name.startswith(("src/","scripts/","configs/","prompts/")):
            require((root/"source"/name).read_bytes()==Path(name).read_bytes(),"Exported source/config differs: "+name)
    manifest,inputs=load_inputs("configs/heldout.manifest.json","data/phase7-heldout")
    run=root/"run"
    request=json.loads((run/"final_request.json").read_text())
    require(request=={"phase6_freeze_sha256":protocol["phase6_freeze_sha256"],"protocol_sha256":digest(Path("configs/phase7.protocol.json").read_bytes()),
                      "manifest_sha256":digest(Path("configs/heldout.manifest.json").read_bytes()),"labels_accessed":False},"Run request differs")
    runtime=json.loads((run/"calibration_runtime.json").read_text())
    require(runtime==json.loads(Path("configs/phase7.runtime.json").read_text()),"Frozen runtime differs")
    require(runtime["sha256"]==digest(canonical(runtime["identity"])),"Runtime checksum differs")
    config=load_inference_config(Path("configs/phase3.json"))
    prompt=Path(config.prompt_path).read_text(encoding="utf-8")
    template=Path("prompts/self_check.v1.txt").read_text(encoding="utf-8")
    identity={"config":config.model_dump(mode="json"),"reader_sha256":source_fingerprint(),"prompt_sha256":digest(prompt.encode()),"runtime_sha256":runtime["sha256"]}
    backend=SharedInference(run/"records",identity,mode="replay")
    require(backend.identity_sha256==policy.inference_identity_sha256,"Frozen inference identity differs")
    source_receipt=json.loads(Path("configs/patram.source-review.json").read_text())
    require(json.loads((run/"source_review.json").read_text())==source_receipt,"Model source review differs")
    require(json.loads((run/"source_manifest.json").read_text())["files"]==source_receipt["files"],"Model source inventory differs")
    methods=[*experiment.evaluation.methods,"no_test_selective"]
    results={name:[] for name in methods}; states={}; keys=set(); self_keys=set(); records={}; self_records=[]
    budget=Budget(experiment.scheduler.max_tests,experiment.scheduler.max_estimated_seconds)
    with tempfile.TemporaryDirectory(prefix="heldout-review-") as temporary:
        temp=Path(temporary)
        for row,source,context in inputs:
            name=row["document_id"]; job=run/"jobs"/name
            for kind in ("image","evidence"):
                require(digest((root/"source/data/phase7-heldout"/row[kind+"_path"]).read_bytes())==row[kind+"_sha256"],"Exported input changed")
            original=backend.lookup(row["image_sha256"])
            require(original is not None,"Original response missing")
            keys.add(original["cache_key"]); records[original["cache_key"]]=original
            original={**original,"document_id":name,"original_sha256":row["image_sha256"]}
            require(json.loads((job/"baseline_reservation.json").read_text())=={"document_id":name,"original_sha256":row["image_sha256"],"identity_sha256":backend.identity_sha256},"Original reservation differs")
            normalized=(original.get("parsed") or {}).get("normalized")
            pool=candidate_pool(source,context,normalized,temp/"copies"/name,experiment.scheduler.estimated_test_seconds) if normalized else []
            adapted=[]
            for candidate in pool:
                if candidate.transform.validity=="valid":
                    transform,_=verify_construction(candidate.transform,job/"copies")
                    candidate=replace(candidate,transform=transform)
                    reservation=job/"reference_reservations"/(transform.transformed_sha256+".json")
                    require(json.loads(reservation.read_text())=={"image_sha256":transform.transformed_sha256,"identity_sha256":backend.identity_sha256},"Reference reservation differs")
                    keys.add(backend.key(transform.transformed_sha256))
                adapted.append(candidate)
            pool=adapted; states[name]=[c.transform.validity for c in pool]
            catalog=json.loads((job/"candidate_catalog.json").read_text())["candidates"]
            expected=[{"estimated_seconds":c.estimated_seconds,**c.transform.to_dict()} for c in pool]
            for items in (catalog,expected):
                for item in items:
                    item.pop("transformed_path",None); item.pop("mask_path",None)
            require(canonical(catalog)==canonical(expected),"Candidate catalog differs")
            journal=temp/"journals"/(name+".json"); journal.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(job/"selection.json",journal)
            cover=run_cover(source,original,context,pool,backend,prompt,budget,journal,policy=policy)
            cover.update(method="cover",original_inference={"historical_seconds":original["latency_ms"]/1000})
            document={"cover":cover,"vanilla":direct_result(original,"vanilla")}
            current_prompt=self_check_prompt(prompt,template,original.get("raw_output"))
            self_identity={**identity,"prompt_sha256":digest(current_prompt.encode()),"method":"self_check.v1"}
            sb=SharedInference(run/"self_check_records",self_identity,mode="replay")
            require(json.loads((job/"self_check_reservation.json").read_text())=={"image_sha256":row["image_sha256"],"identity_sha256":sb.identity_sha256},"Self-check reservation differs")
            revised=sb.infer(source,row["image_sha256"],current_prompt); self_keys.add(revised["cache_key"]); self_records.append(revised)
            document["self_check"]=direct_result({**revised,"document_id":name,"original_sha256":row["image_sha256"]},"self_check",baseline_seconds=original["latency_ms"]/1000)
            for method in ("fixed_order","random","exhaustive"):
                document[method]=ordered_comparison(source,original,context,pool,PlanningReplay(run/"records",identity),prompt,budget,policy,method,
                                                    seed=protocol["random_seed"],fixed_order=protocol["fixed_order"])
            no_test=run_cover(source,original,context,pool,PlanningReplay(run/"records",identity),prompt,Budget(0,0),temp/"no-test"/(name+".json"),policy=policy)
            no_test.update(method="no_test_selective",original_inference={"historical_seconds":original["latency_ms"]/1000})
            document["no_test_selective"]=no_test
            for method,result in document.items():
                compare_result(result,json.loads((job/"methods"/(method+".json")).read_text()))
                results[method].append(result)
        require(keys=={p.stem for p in (run/"records").glob("*.json")},"Unaccounted base/reference reads")
        require(self_keys=={p.stem for p in (run/"self_check_records").glob("*.json")},"Unaccounted self-check reads")
        # Audit every physical response only after all method decisions have replayed.
        for row,_,_ in inputs:
            job=run/"jobs"/row["document_id"]
            for p in (job/"reference_reservations").glob("*.json"):
                record=backend.lookup(json.loads(p.read_text())["image_sha256"])
                require(record is not None,"Reference response missing"); records[record["cache_key"]]=record
    sessions=[json.loads(p.read_text()) for p in (run/"sessions").glob("*.json")]
    require(bool(sessions),"No model load session")
    for session in sessions:
        require(all(session["load"][k]==runtime["identity"][k] for k in ("gpu","precision","compute_dtype","cuda_version","total_memory_bytes")),"Load session differs")
        require(session["load"].get("model_class") and session["load"].get("processor_class"),"Missing loaded class evidence")
    warm_identity={"prompt_sha256":digest(prompt.encode()),"runtime":runtime["sha256"],"config":config.model_dump(mode="json"),"slot":"warmup"}
    warmups=[]
    for p in (run/"warmup").rglob("*.json"):
        record=SharedInference(p.parent,warm_identity,mode="replay").lookup(inputs[0][0]["image_sha256"])
        require(record is not None and p.stem==record["cache_key"] and p.parent.name in {s["session_id"] for s in sessions},"Warm-up identity differs")
        warmups.append(record)
    require(len(warmups)==len(sessions),"Warm-up/load counts differ")
    replay=json.loads((run/"replay_summary.json").read_text())
    require(replay["completed_documents"]==50 and not replay["model_loaded_this_process"] and
            replay["new_base_and_transform_calls"]==replay["new_self_check_calls"]==replay["new_warmup_calls"]==0,"Incomplete/nonzero replay")
    all_records=list(records.values())+self_records+warmups
    for record in all_records:
        require(0<record["peak_allocated_bytes"]<=record["peak_reserved_bytes"]<=runtime["identity"]["total_memory_bytes"],"Inconsistent GPU memory evidence")
    # This is the first truth-value access in evaluation; all inference/decisions verified above.
    labels_path=Path(dataset)/"evaluation/held_out/truth.jsonl"
    require(digest(labels_path.read_bytes())==manifest["annotations_sha256"],"Held-out labels changed")
    labels={row["document_id"]:row for row in map(json.loads,labels_path.read_text().splitlines())}
    require(set(labels)=={r[0]["document_id"] for r in inputs},"Held-out label IDs differ")
    reports,curves={},{}
    for method,documents in results.items():
        counts=[document_counts(result,labels[result["document_id"]],states[result["document_id"]] if method not in {"vanilla","self_check"} else []) for result in documents]
        report=aggregate(counts)
        report["document_bootstrap"]=bootstrap_documents(counts,samples=experiment.evaluation.bootstrap_samples,seed=experiment.seed)
        report["prediction_basis"]="revised self-check response" if method=="self_check" else "original baseline response"
        if method=="self_check":
            report["original_error_detection_not_comparable"]=True
            for metric in ("error_detection_recall","false_rejection_rate"):
                report["metrics"][metric]={"numerator":None,"denominator":None,"value":None,
                    "reason":"Self-check can revise values; original-answer flagging/rejection is not directly comparable"}
                report["document_bootstrap"]["intervals"][metric]={"low":None,"high":None,"defined_samples":0}
        reports[method]=report
        if method in {"cover","fixed_order","random","exhaustive"}:
            points=[]
            for threshold in json.loads(Path("configs/phase6.json").read_text())["threshold_grid"]:
                point=aggregate([document_counts(apply_threshold(result,context,threshold),labels[row["document_id"]]) for result,(row,_,context) in zip(documents,inputs)])
                points.append({"threshold":threshold,"coverage":point["metrics"]["coverage"]["value"],"selective_risk":point["metrics"]["selective_risk"]["value"]})
            curves[method]=points
    physical={"baseline_and_transform_reads":len(keys),"self_check_reads":len(self_keys),"warmup_reads":len(warmups),
              "baseline_transform_seconds":sum(r["latency_ms"] for r in records.values())/1000,
              "self_check_seconds":sum(r["latency_ms"] for r in self_records)/1000,
              "warmup_seconds":sum(r["latency_ms"] for r in warmups)/1000,
              "load_download_seconds":sum(s["load"]["load_and_download_seconds"] for s in sessions)}
    report={"phase":7,"scope":"metadata_assisted_synthetic_only","documents":50,"methods":reports,
            "physical_cost":physical,"curves_are_descriptive_not_retuning":True,"threshold_unchanged":policy.threshold,
            "source_protocol_sha256":digest(Path("configs/phase7.protocol.json").read_bytes()),"run_tree_sha256":tree_hash(run),
            "review_new_model_calls":0,"targets_remain_to_assess_at_comparable_risk_coverage":True,
            "limitation":"Generator answerability/regions can withhold errors without failed relations; not automatic runtime error detection"}
    report["physical_error_counts"]=dict(Counter(r["error"] for r in all_records if r.get("error")))
    report["physical_truncations"]=sum(bool(r.get("token_limit_reached")) for r in all_records)
    vanilla,cover,exhaustive=(reports[name] for name in ("vanilla","cover","exhaustive"))
    verror=vanilla["metrics"]["silent_error_rate"]["value"]
    cerror=cover["metrics"]["silent_error_rate"]["value"]
    comparable=(cover["metrics"]["coverage"]["value"]==exhaustive["metrics"]["coverage"]["value"]
                and cover["metrics"]["selective_risk"]["value"] is not None
                and cover["metrics"]["selective_risk"]["value"]==exhaustive["metrics"]["selective_risk"]["value"])
    def total_cost(r): return r["counts"].get("baseline_milliseconds",0)+r["counts"].get("followup_milliseconds",0)
    reduction=(verror-cerror)/verror if verror else None
    cost_reduction=1-total_cost(cover)/total_cost(exhaustive) if comparable and total_cost(exhaustive)>0 else None
    report["target_assessment"]={"silent_error_relative_reduction_vs_vanilla":reduction,
        "silent_error_target_met":reduction>=experiment.targets.silent_error_relative_reduction if reduction is not None else None,
        "coverage_target_met":cover["metrics"]["coverage"]["value"]>=experiment.targets.coverage,
        "detection_recall_target_met":cover["metrics"]["error_detection_recall"]["value"]>=experiment.targets.error_detection_recall
            if cover["metrics"]["error_detection_recall"]["value"] is not None else None,
        "cost_comparable_at_frozen_operating_points":comparable,"reader_seconds_reduction_vs_exhaustive":cost_reduction,
        "cost_target_met":cost_reduction>=experiment.targets.gpu_seconds_reduction_vs_exhaustive if cost_reduction is not None else None,
        "cost_basis":"baseline plus selected reader wall time, loading/warm-up separate; not GPU kernel time",
        "metadata_assisted_not_runtime_gain":True}
    common=set.intersection(*[{p["coverage"] for p in points if p["coverage"]>0 and p["selective_risk"] is not None} for points in curves.values()])
    report["matched_coverage_points"]=[{"coverage":coverage,"methods":{name:[p for p in points if p["coverage"]==coverage] for name,points in curves.items()}}
                                       for coverage in sorted(common)]
    report["matched_coverage_extrapolation"]=False
    failures=[]
    for method,documents in results.items():
        for result in documents:
            label=labels[result["document_id"]]
            truth=Invoice.model_validate(label["truth"]).model_dump()
            predicted=Invoice.model_validate(result["original_normalized"]).model_dump() if result["original_normalized"] else None
            parsed=parse_output(result["original_raw_output"])
            for field,decision in result["fields"].items():
                invalid=field in parsed["field_errors"] and parsed["field_errors"][field]["code"]!="AMBIGUOUS_DATE"
                correct=predicted is not None and not invalid and predicted[field]==truth[field]
                if not correct or (label["answerability"][field]=="supported" and decision["status"]!="accepted"):
                    failures.append({"method":method,"document_id":result["document_id"],"field":field,
                        "source_image":label["image_path"],"expected":label["truth"][field],"observed":decision["normalized_value"],
                        "status":decision["status"],"released_value":decision["released_value"],"correct":correct,
                        "failed_relations":result.get("risks",{}).get(field,{}).get("failed"),"reasons":decision["reasons"]})
    output.mkdir(parents=True,exist_ok=True)
    write_json(output/"metrics.json",report); write_json(output/"risk_coverage.json",curves)
    write_json(output/"failure_cases.json",{"cases":failures,"selection":"all incorrect outputs and withheld supported fields; no difficult cases removed"})
    with (output/"summary.csv").open("w",newline="",encoding="utf-8") as handle:
        writer=csv.writer(handle); writer.writerow(["method","accepted","incorrect_accepted","coverage","selective_risk","baseline_seconds","followup_seconds"])
        for name,r in reports.items():
            c=r["counts"]; writer.writerow([name,c.get("accepted",0),c.get("incorrect_accepted",0),r["metrics"]["coverage"]["value"],r["metrics"]["selective_risk"]["value"],c.get("baseline_milliseconds",0)/1000,c.get("followup_milliseconds",0)/1000])
    write_plots(curves,reports,output)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,default=Path("results/phase7-scored"))
    args=parser.parse_args()
    report=evaluate(args.evidence_root,output=args.output)
    print(json.dumps({"phase":7,"documents":report["documents"],"output":str(args.output),"review_new_model_calls":0},indent=2))


if __name__=="__main__":
    main()
