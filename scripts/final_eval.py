"""Frozen held-out collection and six comparisons. No truth-value loading or tuning."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from src.calibration import PlanningReplay
from src.calibration_session import ReviewedSession
from src.config import load_config
from src.cover import Budget, candidate_pool, run_cover, verify_document, _verify_copy
from src.evidence import EvidenceContext
from src.final_methods import direct_result, ordered_comparison, reserved_read
from src.phase1 import SetupError, canonical, digest, load_inference_config, utc_now, write_json
from src.policy import CalibratedPolicy
from src.shared_inference import SharedInference, exclusive_run


FINAL_FILES = ("src/final_methods.py","scripts/final_eval.py")


def verify_frozen():
    record = json.loads(Path("configs/final.freeze.json").read_text(encoding="utf-8"))
    for name,sha in record["source_sha256"].items():
        if digest(Path(name).read_bytes()) != sha:
            raise SetupError("FROZEN_SOURCE_CHANGED",name)
    for name,sha in record["files_sha256"].items():
        if digest((Path("configs")/name).read_bytes()) != sha:
            raise SetupError("FROZEN_CONFIG_CHANGED",name)
    protocol = json.loads(Path("configs/phase7.protocol.json").read_text(encoding="utf-8"))
    if digest(Path("configs/final.freeze.json").read_bytes()) != protocol["phase6_freeze_sha256"]:
        raise SetupError("FROZEN_CONFIG_CHANGED","Phase 6 freeze differs from the locked Phase 7 supplement")
    for name,sha in protocol["source_sha256"].items():
        if digest(Path(name).read_bytes()) != sha:
            raise SetupError("FINAL_SOURCE_CHANGED",name)
    config = load_config("configs/final.yaml")
    policy = CalibratedPolicy.model_validate_json(Path("configs/final.policy.json").read_text(encoding="utf-8"))
    if config.blockers() or config.policy.release_threshold != policy.threshold:
        raise SetupError("FROZEN_CONFIG_CHANGED","Policy/final experiment mismatch")
    return config,policy,protocol


def load_inputs(manifest_path,root):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    frozen = json.loads(Path("configs/morphbench-india-v1.freeze.json").read_text())
    if manifest["split"] != "held_out" or manifest["count"] != 50 or len(manifest["documents"]) != 50 or manifest["dataset_sha256"] != frozen["dataset_sha256"]:
        raise SetupError("INVALID_DATASET","Need the exact fifty held-out sources")
    root = Path(root).resolve()
    rows,ids,hashes = [],set(),set()
    assignments = load_config("configs/final.yaml").dataset.family_assignments
    for row in manifest["documents"]:
        if row["split"] != "held_out" or assignments.get(row["template_family"]) != "held_out":
            raise SetupError("INVALID_DATASET","Non-held-out family/source")
        if not row["dataset_image_path"].startswith("runtime/held_out/images/") or frozen["files"].get(row["dataset_image_path"]) != row["image_sha256"]:
            raise SetupError("INVALID_DATASET","Image differs from frozen held-out manifest")
        if row["document_id"] in ids or row["image_sha256"] in hashes:
            raise SetupError("INVALID_DATASET","Duplicate held-out input")
        ids.add(row["document_id"]); hashes.add(row["image_sha256"])
        loaded = {}
        for kind in ("image","evidence"):
            path = (root/row[kind+"_path"]).resolve()
            if not path.is_relative_to(root) or digest(path.read_bytes()) != row[kind+"_sha256"]:
                raise SetupError("INVALID_DATASET","Input/evidence path or hash differs")
            loaded[kind] = path
        context = EvidenceContext.model_validate_json(loaded["evidence"].read_text(encoding="utf-8"))
        if context.original_sha256 != row["image_sha256"] or context.mode != "metadata_assisted_diagnostic":
            raise SetupError("INVALID_DATASET","Evidence source/mode differs")
        rows.append((row,loaded["image"],context))
    if len({r[0]["template_family"] for r in rows}) != 5:
        raise SetupError("INVALID_DATASET","Five held-out families required")
    return manifest,rows


def self_check_prompt(base,template,raw):
    return base+"\n"+template.replace("{previous_output}",raw if raw is not None else "[previous read failed]")


def _execute(args):
    if any((args.run_dir/name).exists() for name in ("request.json","pilot_request.json","calibration_request.json")):
        raise SetupError("RUN_DIRECTORY_CONFLICT","Use the independent Phase 7 run directory, not an earlier phase's evidence folder")
    experiment,policy,protocol = verify_frozen()
    manifest,inputs = load_inputs(args.manifest,args.data_root)
    if digest(args.manifest.read_bytes()) != protocol["manifest_sha256"]:
        raise SetupError("INVALID_DATASET","Held-out manifest differs from locked supplement")
    config = load_inference_config(Path("configs/phase3.json"))
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    template = Path("prompts/self_check.v1.txt").read_text(encoding="utf-8")
    budget = Budget(experiment.scheduler.max_tests,experiment.scheduler.max_estimated_seconds)
    request = {"phase6_freeze_sha256":protocol["phase6_freeze_sha256"],"protocol_sha256":digest(Path("configs/phase7.protocol.json").read_bytes()),
               "manifest_sha256":digest(args.manifest.read_bytes()),"labels_accessed":False}
    path = args.run_dir/"final_request.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != request:
            raise SetupError("RUN_CONFIG_CHANGED","Preserve prior run and use a new directory")
    elif args.mode == "replay":
        raise SetupError("CACHE_MISS","No original final-run request")
    else:
        write_json(path,request)
    if args.mode == "plan":
        plan = {"phase":7,"mode":"plan","documents":50,"families":5,"model_calls":0,
                "labels_accessed":False,"scope":"metadata_assisted_synthetic_only",
                "expected_initial_reads":"about 231 including exhaustive reference and self-check",
                "maximum_initial_reads":251,"reader_minutes_upper_estimate":251*50/60,
                "methods":experiment.evaluation.methods,"frozen_threshold":policy.threshold,
                "frozen_max_tests":budget.max_tests,"frozen_seconds_budget":budget.max_estimated_seconds}
        write_json(args.run_dir/"plan.json",plan)
        print(json.dumps(plan,indent=2),flush=True)
        return 0
    session = ReviewedSession(config,args.run_dir,args.cache_dir,Path("configs/patram.source-review.json"),
                              prompt,inputs[0][1],inputs[0][0]["image_sha256"],args.mode)
    backend = session.backend()
    if backend.identity_sha256 != policy.inference_identity_sha256:
        raise SetupError("POLICY_MISMATCH","Use the frozen calibration GPU/software environment; policy cannot be rebound on held-out data")
    completed,physical_self_calls,self_hits = [],0,0
    states = Counter()
    for row,source,context in inputs:
        name = row["document_id"]
        job = args.run_dir/"jobs"/name
        print(json.dumps({"document":len(completed)+1,"of":50,"stage":"original_and_cover","document_id":name}),flush=True)
        cover = verify_document(name,source,context,backend,prompt,budget,job,
                                estimated_seconds=experiment.scheduler.estimated_test_seconds,policy=policy)
        if any(error != "INVALID_JSON" for error in cover["errors"]):
            raise SetupError("FINAL_INFERENCE_FAILED","Fatal original/selected read preserved; export partial evidence")
        original_record = backend.lookup(row["image_sha256"])
        original = {**original_record,"document_id":name,"original_sha256":row["image_sha256"]}
        normalized = (original_record.get("parsed") or {}).get("normalized")
        pool = candidate_pool(source,context,normalized,job/"copies",experiment.scheduler.estimated_test_seconds) if normalized else []
        write_json(job/"candidate_catalog.json",{"candidates":[{"estimated_seconds":c.estimated_seconds,**c.transform.to_dict()} for c in pool]})
        states.update(c.transform.validity for c in pool)
        # Collect the exhaustive reference separately. No method ranks by these responses.
        for candidate in sorted(pool,key=lambda c:c.transform.test_id):
            transform = candidate.transform
            if transform.validity != "valid":
                continue
            if not _verify_copy(transform):
                raise SetupError("INPUT_CHANGED","Test image or mask changed")
            print(json.dumps({"document":len(completed)+1,"stage":"exhaustive_reference","operator":transform.operator}),flush=True)
            reference = reserved_read(backend,transform.transformed_path,transform.transformed_sha256,prompt,
                                      job/"reference_reservations"/(transform.transformed_sha256+".json"))
            if reference.get("error") and reference["error"] != "INVALID_JSON":
                raise SetupError("FINAL_INFERENCE_FAILED","Fatal reference read preserved; export partial evidence")
        current_prompt = self_check_prompt(prompt,template,original_record.get("raw_output"))
        print(json.dumps({"document":len(completed)+1,"stage":"self_check"}),flush=True)
        self_identity = {**backend.identity,"prompt_sha256":digest(current_prompt.encode()),"method":"self_check.v1"}
        self_backend = SharedInference(args.run_dir/"self_check_records",self_identity,session.get_reader,mode=args.mode)
        revised = reserved_read(self_backend,source,row["image_sha256"],current_prompt,job/"self_check_reservation.json")
        if revised.get("error") and revised["error"] != "INVALID_JSON":
            raise SetupError("FINAL_INFERENCE_FAILED","Fatal self-check read preserved; export partial evidence")
        physical_self_calls += self_backend.new_calls
        self_hits += self_backend.cache_hits
        revised = {**revised,"document_id":name,"original_sha256":row["image_sha256"]}
        write_json(job/"methods/cover.json",{**cover,"method":"cover"})
        write_json(job/"methods/vanilla.json",direct_result(original,"vanilla"))
        write_json(job/"methods/self_check.json",direct_result(revised,"self_check",baseline_seconds=original_record["latency_ms"]/1000))
        for method in ("fixed_order","random","exhaustive"):
            planner = PlanningReplay(args.run_dir/"records",backend.identity)
            result = ordered_comparison(source,original,context,pool,planner,prompt,budget,policy,method,
                        seed=protocol["random_seed"],fixed_order=protocol["fixed_order"])
            write_json(job/"methods"/(method+".json"),result)
        no_test = run_cover(source,original,context,pool,PlanningReplay(args.run_dir/"records",backend.identity),prompt,
                            Budget(0,0),job/"no_test_journal.json",policy=policy)
        write_json(job/"methods/no_test_selective.json",{**no_test,"method":"no_test_selective",
                    "original_inference":{"historical_seconds":original_record["latency_ms"]/1000}})
        completed.append(name)
        print(json.dumps({"completed":len(completed),"of":50,"document_id":name,"candidate_states":dict(Counter(c.transform.validity for c in pool)),
                          "cover_reads":cover["budget"]["unique_selected_reads"],"stage":"six_methods_checkpointed"}),flush=True)
        fatal = [r["error"] for r in [original_record,revised] if r.get("error") and r["error"] != "INVALID_JSON"]
        if fatal:
            break
    summary = {"phase":7,"mode":args.mode,"completed_documents":len(completed),"expected_documents":50,
               "scope":"metadata_assisted_synthetic_only","methods":experiment.evaluation.methods,
               "new_base_and_transform_calls":backend.new_calls,"new_self_check_calls":physical_self_calls,
               "cache_hits_base_and_transform":backend.cache_hits,"cache_hits_self_check":self_hits,
               "new_warmup_calls":session.warmup_calls,"model_loaded_this_process":session.reader is not None,
               "candidate_states":dict(states),"labels_accessed":False,"accuracy_evaluated":False,
               "threshold_unchanged":policy.threshold,"inference_identity_sha256":backend.identity_sha256,
               "cost_accounting":"Physical calls are deduplicated; per-method historical costs must not be summed as physical spend",
               "ablations":{"no_test_selective":"included","no_adaptive_priority":"identical to COVER because frozen max_tests=1",
                            "per_field":"not run; repeated per-field reads would need additional measured calls"},
               "g7_status":"pending_independent_evidence_review_and_scoring","created_at":utc_now()}
    write_json(args.run_dir/("replay_summary.json" if args.mode=="replay" else "final_summary.json"),summary)
    print(json.dumps(summary,indent=2),flush=True)
    return 0 if len(completed)==50 else 2


def execute(args):
    with exclusive_run(args.run_dir/"final.lock"):
        return _execute(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("plan","live","replay"),default="plan")
    parser.add_argument("--manifest",type=Path,default=Path("configs/heldout.manifest.json"))
    parser.add_argument("--data-root",type=Path,default=Path("data/phase7-heldout"))
    parser.add_argument("--run-dir",type=Path,default=Path("results/phase7-heldout-v1"))
    parser.add_argument("--cache-dir",type=Path,default=Path(".cache/huggingface"))
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as exc:
        error = {"status":"blocked","error_code":exc.code if isinstance(exc,SetupError) else "FINAL_EVALUATION_FAILED",
                 "message":str(exc) if isinstance(exc,SetupError) else type(exc).__name__+": inspect source/config/cache",
                 "success_claimed":False,"created_at":utc_now()}
        write_json(args.run_dir/"last_error.json",error)
        print(json.dumps(error,indent=2),file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
