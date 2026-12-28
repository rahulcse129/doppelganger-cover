"""Calibration-only inference and a distinct live runtime practice page; no truth values."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from scripts.cover_pilot import engine_fingerprint
from src.calibration_session import ReviewedSession
from src.cover import Budget, verify_document
from src.evidence import EvidenceContext
from src.phase1 import SetupError, canonical, digest, load_inference_config, utc_now, write_json
from src.shared_inference import exclusive_run


PHASE6_FILES = ("src/metrics.py", "src/calibration.py", "src/calibration_session.py", "scripts/calibration_run.py")


def phase6_fingerprint():
    return digest(canonical({"engine": engine_fingerprint(),
                             "phase6": {name: digest(Path(name).read_bytes()) for name in PHASE6_FILES}}))


def load_inputs(manifest_path, data_root):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if manifest["scope"] != "metadata_assisted_synthetic_calibration" or manifest["count"] != 30 or len(manifest["documents"]) != 30:
        raise SetupError("INVALID_DATASET", "Only the frozen thirty-page calibration split is allowed")
    frozen = json.loads(Path("configs/morphbench-india-v1.freeze.json").read_text(encoding="utf-8"))
    if manifest["dataset_sha256"] != frozen["dataset_sha256"]:
        raise SetupError("INVALID_DATASET", "Frozen dataset identity differs")
    root = Path(data_root).resolve()
    inputs, ids, images = [], set(), set()
    for row in manifest["documents"] + [manifest["practice"]]:
        practice = row.get("split") == "practice"
        if row["document_id"] in ids or row["image_sha256"] in images:
            raise SetupError("INVALID_DATASET", "Duplicate source or document")
        ids.add(row["document_id"])
        images.add(row["image_sha256"])
        if practice:
            if row["image_sha256"] in frozen["files"].values():
                raise SetupError("INVALID_DATASET", "Practice source is not distinct from the frozen dataset")
        elif row["split"] != "calibration" or frozen["files"].get(row["dataset_image_path"]) != row["image_sha256"] or not row["dataset_image_path"].startswith("runtime/calibration/images/"):
            raise SetupError("INVALID_DATASET", "Non-calibration or unpinned source")
        loaded = {}
        for kind in ("image", "evidence"):
            path = (root / row[kind + "_path"]).resolve()
            if not path.is_relative_to(root) or digest(path.read_bytes()) != row[kind + "_sha256"]:
                raise SetupError("INVALID_DATASET", "Changed calibration asset or path")
            loaded[kind] = path
        context = EvidenceContext.model_validate_json(loaded["evidence"].read_text(encoding="utf-8"))
        if context.original_sha256 != row["image_sha256"] or context.mode != ("runtime" if practice else "metadata_assisted_diagnostic"):
            raise SetupError("INVALID_DATASET", "Evidence mode or source differs")
        if practice and any(field.validated or field.regions or field.answerability.value != "unknown" for field in context.fields.values()):
            raise SetupError("INVALID_DATASET", "Practice must not contain hidden source boxes/answerability")
        inputs.append((row, loaded["image"], context))
    return manifest, inputs[:-1], inputs[-1]


def _execute(args):
    settings = json.loads(args.settings.read_text(encoding="utf-8"))
    if settings["scope"] != "metadata_assisted_synthetic_calibration" or settings["release_threshold"] is not None or settings["final_evaluation_frozen"]:
        raise SetupError("INVALID_CONFIG", "Inference collection cannot choose or freeze the release threshold")
    budget = Budget(settings["max_tests"], settings["max_estimated_seconds"])
    config = load_inference_config(args.config)
    manifest, inputs, practice = load_inputs(args.manifest, args.data_root)
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    request = {"manifest_sha256": digest(args.manifest.read_bytes()), "settings": settings,
               "development_costs_sha256": digest(Path("configs/phase6.costs.json").read_bytes()),
               "config": config.model_dump(mode="json"), "source_sha256": phase6_fingerprint(),
               "prompt_sha256": digest(prompt.encode()), "held_out_access": False}
    path = args.run_dir / "calibration_request.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != request:
            raise SetupError("RUN_CONFIG_CHANGED", "Code/config/source changed; preserve this run and use a new run directory")
    elif args.mode == "replay":
        raise SetupError("CACHE_MISS", "No original calibration request")
    else:
        write_json(path, request)
    if args.mode == "plan":
        plan = {"phase": 6, "mode": "plan", "calibration_pages": len(inputs), "practice_pages": 1,
                "model_calls": 0, "truth_values_accessed": False, "held_out_access": False,
                "maximum_first_run_reads": 30*(1+budget.max_tests)+2,
                "expected_first_run_reads": "About 80 including baseline, follow-ups, practice and one warm-up; construction may skip more",
                "estimated_reader_minutes_upper_bound": (30*(1+budget.max_tests)+2)*settings["estimated_test_seconds"]/60,
                "gate": "pending_actual_calibration_practice_review_and_freeze"}
        write_json(args.run_dir / "plan.json", plan)
        print(json.dumps(plan, indent=2), flush=True)
        return 0
    session = ReviewedSession(config, args.run_dir, args.cache_dir, args.review_receipt, prompt,
                              inputs[0][1], inputs[0][0]["image_sha256"], args.mode)
    backend = session.backend()
    results, stopped = [], False
    for row, source, context in inputs:
        result = verify_document(row["document_id"], source, context, backend, prompt, budget,
                                 args.run_dir / "jobs" / row["document_id"], estimated_seconds=settings["estimated_test_seconds"])
        results.append(result)
        print(json.dumps({"completed": len(results), "of": 30, "document_id": row["document_id"],
                          "followup_reads": result["budget"]["unique_selected_reads"], "errors": result["errors"]}), flush=True)
        if any(error != "INVALID_JSON" for error in result["errors"]):
            stopped = True
            break
    practice_result = None
    if len(results) == 30 and not stopped:
        row, source, context = practice
        practice_result = verify_document(row["document_id"], source, context, backend, prompt, budget,
                                          args.run_dir / "practice", estimated_seconds=settings["estimated_test_seconds"])
    summary = {"phase": 6, "mode": args.mode, "scope": settings["scope"], "expected_documents": 30,
               "completed_documents": len(results), "practice_completed": practice_result is not None,
               "new_calls_this_process": backend.new_calls, "cache_hits": backend.cache_hits,
               "new_warmup_calls": session.warmup_calls, "model_loaded_this_process": session.reader is not None,
               "historical_baseline_seconds": sum(r["original_inference"]["historical_seconds"] for r in results),
               "historical_followup_seconds": sum(r["budget"]["historical_measured_seconds"] for r in results),
               "followup_reads": sum(r["budget"]["unique_selected_reads"] for r in results),
               "overrun_documents": sum(r["budget"]["actual_seconds_overrun"] for r in results),
               "original_parse_failure_documents": sum("INVALID_JSON" in r["errors"] and not r["tests"] for r in results),
               "errors": [{"document_id": r["document_id"], "errors": r["errors"]} for r in results if r["errors"]],
               "practice_errors": practice_result["errors"] if practice_result else None,
               "statuses": dict(Counter(f["status"] for r in results for f in r["fields"].values())),
               "inference_identity_sha256": backend.identity_sha256, "labels_accessed": False, "held_out_access": False,
               "threshold_chosen": False, "gate": "pending_independent_review_selection_and_freeze", "created_at": utc_now()}
    write_json(args.run_dir / ("replay_summary.json" if args.mode == "replay" else "calibration_summary.json"), summary)
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if len(results) == 30 and practice_result and not practice_result["errors"] and not stopped else 2


def execute(args):
    with exclusive_run(args.run_dir / "calibration.lock"):
        return _execute(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("plan", "live", "replay"), default="plan")
    parser.add_argument("--settings", type=Path, default=Path("configs/phase6.json"))
    parser.add_argument("--manifest", type=Path, default=Path("configs/calibration.manifest.json"))
    parser.add_argument("--data-root", type=Path, default=Path("data/phase6-calibration"))
    parser.add_argument("--config", type=Path, default=Path("configs/phase3.json"))
    parser.add_argument("--review-receipt", type=Path, default=Path("configs/patram.source-review.json"))
    parser.add_argument("--run-dir", type=Path, default=Path("results/phase6-calibration-v1"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/huggingface"))
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as exc:
        error = {"status": "blocked", "error_code": exc.code if isinstance(exc, SetupError) else "CALIBRATION_FAILED",
                 "message": str(exc) if isinstance(exc, SetupError) else type(exc).__name__ + ": inspect calibration setup/assets",
                 "success_claimed": False, "created_at": utc_now()}
        write_json(args.run_dir / "last_error.json", error)
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
