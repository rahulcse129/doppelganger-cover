"""Five-page development-only COVER pilot, genuine selected responses and zero-call replay."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import uuid

from src.baseline import prepare_reviewed_model, source_fingerprint as baseline_fingerprint
from src.cover import Budget, candidate_pool, run_cover
from src.evidence import EvidenceContext
from src.normalization import parse_output
from src.phase1 import SetupError, canonical, digest, environment_record, load_inference_config, preflight, utc_now, write_json
from src.shared_inference import SharedInference, exclusive_run


ENGINE_FILES = (
    "src/cover.py", "src/risk.py", "src/policy.py", "src/shared_inference.py", "src/evidence.py",
    "src/oracle.py", "src/operators/__init__.py", "src/operators/base.py", "src/operators/value_swap.py",
    "src/operators/evidence_drop.py", "src/operators/distractor.py", "scripts/cover_pilot.py",
)


def engine_fingerprint():
    return digest(canonical({"baseline": baseline_fingerprint(),
                             "engine": {name: digest(Path(name).read_bytes()) for name in ENGINE_FILES}}))


def load_pilot(manifest_path, data_root):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if (manifest.get("scope") != "metadata_assisted_development_pilot" or manifest.get("count") != 5
            or len(manifest["documents"]) != 5):
        raise SetupError("INVALID_DATASET", "Only the fixed five-page development pilot is allowed")
    dev = json.loads(Path("configs/development.manifest.json").read_text(encoding="utf-8"))
    permitted = {row["document_id"]: row["sha256"] for row in dev["inputs"]}
    if manifest["dataset_sha256"] != dev["dataset_sha256"]:
        raise SetupError("INVALID_DATASET", "Pilot source dataset changed")
    root = Path(data_root).resolve()
    result, seen = [], set()
    for row in manifest["documents"]:
        if row["split"] != "development" or row["document_id"] in seen or permitted.get(row["document_id"]) != row["original_sha256"]:
            raise SetupError("INVALID_DATASET", "Pilot contains duplicate or non-development sources")
        seen.add(row["document_id"])
        loaded = {}
        for kind in ("image", "baseline", "evidence"):
            path = (root / row[kind + "_path"]).resolve()
            if not path.is_relative_to(root) or digest(path.read_bytes()) != row[kind + "_sha256"]:
                raise SetupError("INVALID_DATASET", "Pilot asset path or hash differs")
            loaded[kind] = path if kind == "image" else json.loads(path.read_text(encoding="utf-8"))
        context = EvidenceContext.model_validate(loaded["evidence"])
        baseline = loaded["baseline"]
        if (context.mode != "metadata_assisted_diagnostic" or context.original_sha256 != row["original_sha256"]
                or row["image_sha256"] != row["original_sha256"] or baseline.get("origin") != "live_patram"
                or baseline.get("document_id") != row["document_id"]
                or baseline.get("original_sha256") != row["original_sha256"]
                or baseline.get("record_id") != row["baseline_record_id"]
                or baseline.get("parsed") != parse_output(baseline.get("raw_output"))
                or baseline.get("error") or baseline["parsed"]["normalized"] is None):
            raise SetupError("INVALID_BASELINE", "Pilot baseline/evidence provenance differs")
        result.append((row, loaded["image"], baseline, context))
    return manifest, result


def _execute(args):
    settings = json.loads(args.pilot_config.read_text(encoding="utf-8"))
    if (settings["scope"] != "metadata_assisted_development_pilot" or settings["release_threshold"] is not None
            or settings["final_evaluation_frozen"] or settings["baseline_mode"] != "verified_phase3_reuse"):
        raise SetupError("INVALID_CONFIG", "Pilot cannot freeze or calibrate a release policy")
    budget = Budget(settings["max_tests"], settings["max_estimated_seconds"])
    config = load_inference_config(args.config)
    manifest, inputs = load_pilot(args.manifest, args.data_root)
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    for row, image, original, context in inputs:
        if original["model_id"] != config.model_id or original["revision"] != config.revision or original["precision"] != config.precision:
            raise SetupError("INVALID_BASELINE", "Original Patram identity differs from follow-up configuration")
    request = {"manifest_sha256": digest(args.manifest.read_bytes()), "settings": settings,
               "config": config.model_dump(mode="json"), "engine_sha256": engine_fingerprint(),
               "prompt_sha256": digest(prompt.encode()), "evidence_mode": "metadata_assisted_diagnostic"}
    request_path = args.run_dir / "pilot_request.json"
    if request_path.exists():
        if json.loads(request_path.read_text(encoding="utf-8")) != request:
            raise SetupError("RUN_CONFIG_CHANGED", "Preserve the old run; use a new directory after changing code/config/data")
    elif args.mode == "replay":
        raise SetupError("CACHE_MISS", "Pilot replay requires a saved live request")
    else:
        write_json(request_path, request)
    pools = [(row, image, original, context,
              candidate_pool(image, context, original["parsed"]["normalized"],
                             args.run_dir / "copies" / row["document_id"], settings["estimated_test_seconds"]))
             for row, image, original, context in inputs]
    if args.mode == "plan":
        report = {"phase": 5, "mode": "plan", "documents": len(inputs), "model_loaded": False,
                  "followup_calls": 0, "baseline_reused": len(inputs), "scope": settings["scope"],
                  "candidates": [{"document_id": row["document_id"],
                                  "tests": [c.transform.to_dict() for c in pool]} for row, _, _, _, pool in pools],
                  "gate": "pending_real_pilot"}
        write_json(args.run_dir / "plan.json", report)
        print(json.dumps({"mode": "plan", "documents": len(inputs), "followup_calls": 0,
                          "candidate_validity": dict(Counter(c.transform.validity for *_, pool in pools for c in pool))}), flush=True)
        return 0
    runtime_path = args.run_dir / "pilot_runtime.json"
    runtime = json.loads(runtime_path.read_text(encoding="utf-8")) if runtime_path.exists() else None
    if runtime and runtime["sha256"] != digest(canonical(runtime["identity"])):
        raise SetupError("INVALID_CACHE", "Runtime identity changed")
    reader = None
    warmup_calls = 0
    session = str(uuid.uuid4())

    def get_reader():
        nonlocal runtime, reader, warmup_calls
        if reader is not None:
            return reader
        setup = preflight(args.cache_dir)
        write_json(args.run_dir / "preflight.json", setup)
        if setup["blockers"]:
            raise SetupError("SETUP_BLOCKED", "; ".join(setup["blockers"]))
        prepare_reviewed_model(config, args.run_dir, args.cache_dir, args.review_receipt)
        from src.patram import PatramReader
        loaded_reader = PatramReader(config, args.run_dir, args.cache_dir)
        print(json.dumps({"stage": "loading_reviewed_patram", "revision": config.revision}), flush=True)
        loaded = loaded_reader.load()
        current = {"environment": environment_record(), "gpu": loaded["gpu"],
                   "precision": loaded["precision"], "compute_dtype": loaded["compute_dtype"],
                   "total_memory_bytes": loaded["total_memory_bytes"], "cuda_version": loaded["cuda_version"]}
        new_runtime = {"identity": current, "sha256": digest(canonical(current))}
        if runtime is not None and runtime != new_runtime:
            raise SetupError("RUNTIME_CHANGED", "Partial resume requires the same GPU/software/precision")
        runtime = new_runtime
        write_json(runtime_path, runtime)
        write_json(args.run_dir / "sessions" / (session + ".json"), {"session_id": session, "load": loaded, "created_at": utc_now()})
        # A separately audited warm-up is not a selected counterfactual read.
        warmup = SharedInference(args.run_dir / "warmup" / session,
                                  {"prompt_sha256": request["prompt_sha256"], "runtime": runtime["sha256"],
                                   "config": config.model_dump(mode="json"), "slot": "warmup"}, lambda: loaded_reader)
        warmup_record = warmup.infer(inputs[0][1], inputs[0][0]["original_sha256"], prompt)
        warmup_calls += warmup.new_calls
        if warmup_record["error"]:
            raise SetupError("WARMUP_FAILED", "Warm-up failed; saved attempt is separate from follow-up budget")
        reader = loaded_reader
        return reader

    needs_inference = budget.max_tests > 0 and budget.max_estimated_seconds >= settings["estimated_test_seconds"] and any(
        c.transform.validity == "valid" for *_, pool in pools for c in pool)
    if runtime is None and needs_inference:
        if args.mode == "replay":
            raise SetupError("CACHE_MISS", "No original GPU runtime identity exists")
        get_reader()
    # Scheduler settings belong in the selection journal, not the read cache key.
    identity = {"config": config.model_dump(mode="json"), "reader_sha256": baseline_fingerprint(),
                "prompt_sha256": request["prompt_sha256"],
                "runtime_sha256": runtime["sha256"] if runtime else "not_loaded"}
    backend = SharedInference(args.run_dir / "records", identity, get_reader, mode=args.mode)
    results = []
    for row, image, original, context, pool in pools:
        result = run_cover(image, original, context, pool, backend, prompt, budget,
                           args.run_dir / "journals" / (row["document_id"] + ".json"))
        write_json(args.run_dir / "documents" / (row["document_id"] + ".json"), result)
        results.append(result)
        print(json.dumps({"document_id": row["document_id"], "stop": result["stop_reason"],
                          "reads": result["budget"]["unique_selected_reads"], "errors": result["errors"]}), flush=True)
        if result["errors"]:
            break
    summary = {"phase": 5, "mode": args.mode, "scope": settings["scope"], "expected_documents": 5,
               "completed_documents": len(results), "baseline_records_reused": len(results),
               "new_followup_calls": backend.new_calls, "cache_hits": backend.cache_hits,
               "new_warmup_calls": warmup_calls, "model_loaded_this_process": reader is not None,
               "unique_selected_reads": sum(r["budget"]["unique_selected_reads"] for r in results),
               "historical_followup_seconds": sum(r["budget"]["historical_measured_seconds"] for r in results),
               "actual_overrun_documents": sum(r["budget"]["actual_seconds_overrun"] for r in results),
               "statuses": dict(Counter(field["status"] for result in results for field in result["fields"].values())),
               "relation_outcomes": dict(Counter(rel["outcome"] for result in results for test in result["tests"]
                                                 for evaluation in test["evaluations"] for rel in evaluation["relations"])),
               "errors": [error for result in results for error in result["errors"]],
               "release_policy_calibrated": False, "gate": "pending_independent_evidence_review",
               "inference_identity_sha256": backend.identity_sha256, "created_at": utc_now()}
    write_json(args.run_dir / ("replay_summary.json" if args.mode == "replay" else "pilot_summary.json"), summary)
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if len(results) == 5 and not summary["errors"] else 2


def execute(args):
    with exclusive_run(args.run_dir / "pilot.lock"):
        return _execute(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("plan", "live", "replay"), default="plan")
    parser.add_argument("--pilot-config", type=Path, default=Path("configs/phase5-pilot.json"))
    parser.add_argument("--manifest", type=Path, default=Path("configs/phase5-pilot.manifest.json"))
    parser.add_argument("--data-root", type=Path, default=Path("data/phase5-pilot"))
    parser.add_argument("--config", type=Path, default=Path("configs/phase3.json"))
    parser.add_argument("--review-receipt", type=Path, default=Path("configs/patram.source-review.json"))
    parser.add_argument("--run-dir", type=Path, default=Path("results/phase5-dev-pilot-v1"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/huggingface"))
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as exc:
        error = {"status": "blocked", "error_code": exc.code if isinstance(exc, SetupError) else "PILOT_FAILED",
                 "message": str(exc) if isinstance(exc, SetupError) else type(exc).__name__ + ": inspect pilot assets/config",
                 "inference_success_claimed": False, "created_at": utc_now()}
        write_json(args.run_dir / "last_error.json", error)
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
