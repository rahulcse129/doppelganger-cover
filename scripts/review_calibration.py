"""Trusted local calibration review and preregistered selection; never loads a model."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import shutil
import statistics
import tempfile

from scripts.build_calibration_colab import RUNTIME_FILES, restore_local_assets
from scripts.calibration_run import load_inputs, phase6_fingerprint
from scripts.review_cover_pilot import require, verify_construction
from src.baseline import source_fingerprint
from src.calibration import PlanningReplay, apply_threshold, choose_operating_point
from src.cover import Budget, candidate_pool, run_cover
from src.metrics import aggregate, bootstrap_documents, document_counts
from src.phase1 import canonical, digest, load_inference_config, write_json
from src.shared_inference import SharedInference
from src.schema import Invoice


def tree_hash(root):
    return digest(canonical({p.relative_to(root).as_posix(): digest(p.read_bytes())
                             for p in sorted(Path(root).rglob("*")) if p.is_file()}))


def review(root, dataset=Path("data/generated/morphbench-india-v1"), output=Path("docs")):
    root, output = Path(root), Path(output)
    run = root / "run"
    restore_local_assets()
    for name in RUNTIME_FILES:
        if name.startswith(("src/", "scripts/", "configs/", "prompts/")):
            require((root/"source"/name).read_bytes() == Path(name).read_bytes(), "Source changed: "+name)
    settings = json.loads(Path("configs/phase6.json").read_text())
    config = load_inference_config(Path("configs/phase3.json"))
    manifest_path = Path("configs/calibration.manifest.json")
    manifest, inputs, practice = load_inputs(manifest_path, Path("data/phase6-calibration"))
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    request = {"manifest_sha256":digest(manifest_path.read_bytes()),"settings":settings,
               "development_costs_sha256":digest(Path("configs/phase6.costs.json").read_bytes()),
               "config":config.model_dump(mode="json"),"source_sha256":phase6_fingerprint(),
               "prompt_sha256":digest(prompt.encode()),"held_out_access":False}
    require(json.loads((run/"calibration_request.json").read_text()) == request,"Collection request changed")
    runtime = json.loads((run/"calibration_runtime.json").read_text())
    require(runtime["sha256"] == digest(canonical(runtime["identity"])),"Runtime checksum changed")
    rt = runtime["identity"]
    require(rt["gpu"] == "Tesla T4" and rt["precision"] == "4bit", "Unreviewed GPU/precision")
    packages = rt["environment"]["packages"]
    require(packages["torch"].split("+")[0] == "2.10.0" and packages["transformers"] == "4.57.6", "Unreviewed software")
    receipt = json.loads(Path("configs/patram.source-review.json").read_text())
    require(json.loads((run/"source_review.json").read_text()) == receipt,"Source review differs")
    require(json.loads((run/"source_manifest.json").read_text())["files"] == receipt["files"],"Model source differs")
    identity = {"config":config.model_dump(mode="json"),"reader_sha256":source_fingerprint(),
                "prompt_sha256":digest(prompt.encode()),"runtime_sha256":runtime["sha256"]}
    backend = SharedInference(run/"records", identity, mode="replay")
    verified, pools, originals, keys, records = {}, {}, {}, set(), {}
    variants = 0
    with tempfile.TemporaryDirectory(prefix="calibration-review-") as temp:
        temp = Path(temp)
        for row, source, context in inputs+[practice]:
            name = row["document_id"]
            job = run/"practice" if row["split"] == "practice" else run/"jobs"/name
            for kind in ("image","evidence"):
                exported = root/"source/data/phase6-calibration"/row[kind+"_path"]
                require(digest(exported.read_bytes()) == row[kind+"_sha256"],"Exported asset differs")
            original = backend.lookup(row["image_sha256"])
            require(original is not None,"Missing original")
            originals[name] = {**original,"document_id":name,"original_sha256":row["image_sha256"]}
            keys.add(original["cache_key"])
            records[original["cache_key"]] = original
            reservation = json.loads((job/"baseline_reservation.json").read_text())
            require(reservation == {"document_id":name,"original_sha256":row["image_sha256"],"identity_sha256":backend.identity_sha256},"Baseline reservation differs")
            normalized = (original.get("parsed") or {}).get("normalized")
            pool = candidate_pool(source, context, normalized, temp/"copies"/name,settings["estimated_test_seconds"]) if normalized else []
            adapted = []
            for candidate in pool:
                if candidate.transform.validity == "valid":
                    transform, variant = verify_construction(candidate.transform,job/"copies")
                    variants += int(variant)
                    candidate = replace(candidate,transform=transform)
                adapted.append(candidate)
            pools[name] = adapted
            journal = temp/"journals"/(name+".json")
            journal.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(job/"selection.json",journal)
            actual = run_cover(source,originals[name],context,adapted,backend,prompt,
                               Budget(settings["max_tests"],settings["max_estimated_seconds"]),journal)
            saved = json.loads((job/"result.json").read_text())
            for field in actual:
                if field != "budget":
                    require(actual[field] == saved[field],"Replay differs: "+name+":"+field)
            for field in ("unique_selected_reads","estimated_seconds_charged","historical_measured_seconds","actual_seconds_overrun"):
                require(actual["budget"][field] == saved["budget"][field],"Budget changed")
            require(saved["original_inference"]["record_id"] == original["record_id"] and
                    saved["original_inference"]["historical_seconds"] == original["latency_ms"]/1000,"Baseline cost/reference changed")
            require(not actual["errors"],"Unresolved collection errors")
            actual["original_inference"] = {**saved["original_inference"],"new_calls_this_process":0}
            verified[name] = actual
            for test in actual["tests"]:
                record = backend.lookup(test["image_sha256"])
                keys.add(record["cache_key"])
                records[record["cache_key"]] = record
        require(keys == {p.stem for p in (run/"records").glob("*.json")},"Unaccounted inference records")
        pr = verified[practice[0]["document_id"]]
        require(pr["evidence_mode"] == "runtime" and not pr["tests"] and not pr["errors"] and
                all(f["status"] != "accepted" for f in pr["fields"].values()),"Practice did not fail closed")
        sessions = [json.loads(p.read_text()) for p in (run/"sessions").glob("*.json")]
        require(bool(sessions),"No model load session")
        for session in sessions:
            load = session["load"]
            require(all(load[k] == rt[k] for k in ("gpu","precision","compute_dtype","total_memory_bytes","cuda_version")),"Load/runtime mismatch")
        warmups = []
        warm_identity = {"prompt_sha256":digest(prompt.encode()),"runtime":runtime["sha256"],"config":config.model_dump(mode="json"),"slot":"warmup"}
        for path in (run/"warmup").rglob("*.json"):
            record = SharedInference(path.parent,warm_identity,mode="replay").lookup(inputs[0][0]["image_sha256"])
            require(record is not None and record["cache_key"] == path.stem and not record["error"],"Invalid warm-up")
            require(path.parent.name in {s["session_id"] for s in sessions},"Unknown warm-up session")
            warmups.append(record)
        require(len(warmups) == len(sessions),"Warm-up/load count mismatch")
        for record in list(records.values())+warmups:
            require(not record["error"] and not record["timed_out"] and not record.get("token_limit_reached"),"Failed/truncated model read")
            require(0 < record["peak_allocated_bytes"] <= record["peak_reserved_bytes"] <= rt["total_memory_bytes"],"Memory measurements inconsistent")
        cal_results = [verified[row["document_id"]] for row,_,_ in inputs]
        baseline_seconds = sum(r["original_inference"]["historical_seconds"] for r in cal_results)
        followup_seconds = sum(r["budget"]["historical_measured_seconds"] for r in cal_results)
        followup_reads = sum(r["budget"]["unique_selected_reads"] for r in cal_results)
        for filename in ("calibration_summary.json","replay_summary.json"):
            summary = json.loads((run/filename).read_text())
            require(summary["completed_documents"] == 30 and summary["practice_completed"],"Incomplete run")
            require(summary["historical_baseline_seconds"] == baseline_seconds and summary["historical_followup_seconds"] == followup_seconds
                    and summary["followup_reads"] == followup_reads,"Aggregate cost differs")
            require(summary["inference_identity_sha256"] == backend.identity_sha256 and not summary["errors"] and not summary["practice_errors"],"Summary errors/identity")
        replay = json.loads((run/"replay_summary.json").read_text())
        require(replay["new_calls_this_process"] == replay["new_warmup_calls"] == 0 and not replay["model_loaded_this_process"]
                and replay["cache_hits"] == len(keys),"Replay generated or omitted reads")
        # Only now open calibration truth. Never open held-out labels/outputs.
        labels_path = Path(dataset)/"evaluation/calibration/truth.jsonl"
        require(digest(labels_path.read_bytes()) == manifest["calibration_labels_sha256"],"Calibration labels changed")
        labels = {r["document_id"]:r for r in map(json.loads,labels_path.read_text().splitlines())}
        require(set(labels) == {r[0]["document_id"] for r in inputs},"Calibration label IDs differ")
        points, point_counts, trial_results = [], {}, {}
        for maximum in settings["budget_trials"]:
            results = []
            for row,source,context in inputs:
                name = row["document_id"]
                if maximum == settings["max_tests"]:
                    result = verified[name]
                else:
                    planner = PlanningReplay(run/"records",identity)
                    result = run_cover(source,originals[name],context,pools[name],planner,prompt,
                                       Budget(maximum,maximum*settings["estimated_test_seconds"]),temp/"trials"/str(maximum)/(name+".json"))
                    result["original_inference"] = verified[name]["original_inference"]
                    require(planner.new_calls == 0,"Planning replay made a call")
                results.append(result)
            trial_results[maximum] = results
            for threshold in settings["threshold_grid"]:
                counts = [document_counts(apply_threshold(result,context,threshold),labels[row["document_id"]],
                                          [c.transform.validity for c in pools[row["document_id"]]])
                          for result,(row,_,context) in zip(results,inputs)]
                point = {"max_tests":maximum,"threshold":threshold,"summary":aggregate(counts)}
                points.append(point)
                point_counts[(maximum,threshold)] = counts
        selection = choose_operating_point(points,empirical_risk_cap=settings["empirical_selective_risk_cap"],
                    target_coverage=settings["coverage_target"],minimum_accepted=settings["minimum_accepted_fields"])
        if selection["selected"]:
            selected = selection["selected"]
            selection["document_bootstrap"] = bootstrap_documents(point_counts[(selected["max_tests"],selected["threshold"])],
                                                  samples=settings["bootstrap_samples"],seed=settings["seed"])
        failures = []
        if selection["selected"]:
            for result,(row,_,context) in zip(trial_results[selected["max_tests"]],inputs):
                label = labels[row["document_id"]]
                predicted = Invoice.model_validate(result["original_normalized"]).model_dump()
                truth = Invoice.model_validate(label["truth"]).model_dump()
                decisions = apply_threshold(result,context,selected["threshold"])["fields"]
                for name in truth:
                    if predicted[name] != truth[name]:
                        failures.append({"document_id":row["document_id"],"field_id":name,
                            "expected":label["truth"][name],"predicted":result["original_normalized"][name],
                            "answerability":label["answerability"][name],"status":decisions[name]["status"],
                            "released_value":decisions[name]["released_value"],
                            "failed_relations":result["risks"][name]["failed"],
                            "reasons":decisions[name]["reasons"]})
    receipt = {"phase":6,"collection_review":"passed","evidence_root":root.as_posix(),"run_tree_sha256":tree_hash(run),
               "source_sha256":phase6_fingerprint(),"manifest_sha256":digest(manifest_path.read_bytes()),
               "labels_sha256":manifest["calibration_labels_sha256"],"settings_sha256":digest(Path("configs/phase6.json").read_bytes()),
               "inference_identity_sha256":backend.identity_sha256,"documents":30,"practice_verified":True,
               "practice_scope":"live runtime with unknown localization; review/abstain only",
               "baseline_reads":30,"followup_reads":followup_reads,"practice_reads":1,"warmup_reads":len(warmups),
               "baseline_seconds":baseline_seconds,"followup_seconds":followup_seconds,
               "zero_call_replay_verified":True,"png_encoding_variants":variants,
               "relation_outcomes":dict(Counter(rel["outcome"] for r in cal_results for t in r["tests"] for e in t["evaluations"] for rel in e["relations"])),
               "selection":selection,"held_out_outputs_read":False,"review_new_model_calls":0,
               "preserved_baseline_failures":failures,
               "scope":"metadata_assisted_synthetic_only","final_freeze_issued":False}
    write_json(output/"PHASE6_CALIBRATION_REVIEW.json",receipt)
    write_json(output/"PHASE6_CALIBRATION_SWEEP.json",{"points":points,"selection_rule":settings["selection_rule"]})
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root",type=Path,required=True)
    args = parser.parse_args()
    receipt = review(args.evidence_root)
    print(json.dumps({key:value for key,value in receipt.items() if key != "selection"},indent=2))
    print(json.dumps(receipt["selection"],indent=2))


if __name__ == "__main__":
    main()
