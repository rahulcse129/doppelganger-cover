"""Run or replay the frozen development baseline; never reads evaluation labels."""

import argparse
import json
from pathlib import Path
import statistics
import sys
import time
import uuid

from src.baseline import (
    checkpoint_key, load_development, prepare_reviewed_model, read_checkpoint, source_fingerprint,
)
from src.normalization import parse_output
from src.phase1 import (
    SetupError, canonical, digest, environment_record, load_inference_config,
    preflight, save_record, utc_now, write_json,
)


def identity(request_sha, runtime_sha, row, ingested, slot="baseline"):
    return {"request_sha256": request_sha, "runtime_sha256": runtime_sha,
            "document_id": row["document_id"], "original_sha256": row["sha256"],
            "image_sha256": ingested.image_sha256, "slot": slot}


def perform_call(reader, row, ingested, prompt, request, runtime, records_dir, session, slot="baseline"):
    expected = identity(request, runtime, row, ingested, slot)
    key = checkpoint_key(request, runtime, row, ingested.image_sha256, slot)
    if digest(ingested.image_path.read_bytes()) != ingested.image_sha256:
        raise SetupError("INVALID_FILE", "Immutable input copy changed before inference")
    started = time.perf_counter()
    try:
        response = reader.extract(ingested.image_path, prompt)
        parsed = parse_output(response["raw_output"])
        error = "TIMEOUT" if response["timed_out"] else parsed["error"]
        error_type = None
    except Exception as exc:
        response = {"raw_output": None, "latency_ms": (time.perf_counter() - started) * 1000,
                    "generation_ms": None, "peak_allocated_bytes": None, "peak_reserved_bytes": None,
                    "timed_out": isinstance(exc, SetupError) and exc.code == "TIMEOUT"}
        parsed, error = None, exc.code if isinstance(exc, SetupError) else "MODEL_INFERENCE_FAILED"
        error_type = type(exc).__name__
    if digest(ingested.image_path.read_bytes()) != ingested.image_sha256:
        raise SetupError("INVALID_FILE", "Immutable input copy changed during inference")
    record = {**expected, **response, "record_id": str(uuid.uuid4()), "created_at": utc_now(),
              "session_id": session, "origin": "live_patram", "cache_key": key,
              "model_id": reader.config.model_id, "revision": reader.config.revision,
              "precision": reader.precision, "parsed": parsed, "error": error, "error_type": error_type}
    save_record(records_dir, record)
    print(json.dumps({"document_id": row["document_id"], "slot": slot,
                      "latency_ms": record["latency_ms"], "error": error,
                      "field_errors": list(parsed["field_errors"]) if parsed else []}), flush=True)
    return record


def execute(args):
    config = load_inference_config(args.config)
    run_dir = args.run_dir
    spec, images = load_development(args.dataset_root, args.manifest, run_dir / "inputs")
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    request = {"split": "development", "dataset_sha256": spec["dataset_sha256"],
               "manifest_sha256": digest(args.manifest.read_bytes()), "config": config.model_dump(),
               "prompt_sha256": digest(prompt.encode()), "source_sha256": source_fingerprint(),
               "inputs": [row for row, _ in images]}
    request_sha = digest(canonical(request))
    request_path = run_dir / "request.json"
    if request_path.exists():
        if json.loads(request_path.read_text(encoding="utf-8")) != request:
            raise SetupError("RUN_CONFIG_CHANGED", "Use a new run directory after changing inputs, code, config or prompt")
    elif args.mode == "replay":
        raise SetupError("CACHE_MISS", "No original baseline request exists")
    else:
        write_json(request_path, request)
    runtime_path = run_dir / "runtime.json"
    runtime = json.loads(runtime_path.read_text(encoding="utf-8")) if runtime_path.exists() else None
    if runtime and runtime["sha256"] != digest(canonical(runtime["identity"])):
        raise SetupError("INVALID_CACHE", "Runtime identity changed")
    records_dir = run_dir / "records"
    records = [None] * len(images)
    if runtime:
        for i, (row, ingested) in enumerate(images):
            key = checkpoint_key(request_sha, runtime["sha256"], row, ingested.image_sha256)
            records[i] = read_checkpoint(records_dir, key, identity(request_sha, runtime["sha256"], row, ingested))
    hits = sum(record is not None for record in records)
    if args.mode == "replay" and hits != len(images):
        raise SetupError("CACHE_MISS", "Replay requires every original development checkpoint")
    session, calls = str(uuid.uuid4()), 0
    if hits != len(images):
        setup = preflight(args.cache_dir)
        write_json(run_dir / "preflight.json", setup)
        if setup["blockers"]:
            raise SetupError("SETUP_BLOCKED", "; ".join(setup["blockers"]))
        prepare_reviewed_model(config, run_dir, args.cache_dir, args.review_receipt)
        from src.patram import PatramReader
        reader = PatramReader(config, run_dir, args.cache_dir)
        print(json.dumps({"stage": "loading_reviewed_patram", "revision": config.revision}), flush=True)
        loaded = reader.load()
        current = {"environment": environment_record(), "gpu": loaded["gpu"],
                   "total_memory_bytes": loaded["total_memory_bytes"], "precision": loaded["precision"],
                   "compute_dtype": loaded["compute_dtype"], "cuda_version": loaded["cuda_version"],
                   "source_sha256": request["source_sha256"]}
        new_runtime = {"identity": current, "sha256": digest(canonical(current))}
        if runtime and runtime != new_runtime:
            raise SetupError("RUNTIME_CHANGED", "Partial resume requires the original GPU/precision/software environment")
        runtime = new_runtime
        write_json(runtime_path, runtime)
        write_json(run_dir / "sessions" / f"{session}.json", {"session_id": session, "created_at": utc_now(), "load": loaded})
        row, ingested = images[0]
        warmup = perform_call(reader, row, ingested, prompt, request_sha, runtime["sha256"],
                              run_dir / "warmup", session, "warmup/" + session)
        calls += 1
        if warmup["error"] in {"TIMEOUT", "MODEL_INFERENCE_FAILED"}:
            raise SetupError(warmup["error"], "Warm-up failed; preserved attempt, inspect runtime before continuing")
        for i, (row, ingested) in enumerate(images):
            if records[i] is not None:
                continue
            records[i] = perform_call(reader, row, ingested, prompt, request_sha, runtime["sha256"], records_dir, session)
            calls += 1
            if records[i]["raw_output"] is None or records[i]["error"] == "TIMEOUT":
                break
    completed = [record for record in records if record is not None]
    errors = [{"document_id": r["document_id"], "error": r["error"]} for r in completed if r["error"]]
    latencies = [record["latency_ms"] for record in completed]
    summary = {"phase": 3, "mode": args.mode, "split": "development", "expected_documents": 20,
               "completed_documents": len(completed), "new_calls_this_process": calls,
               "cache_hits_this_process": hits, "errors": errors,
               "native_null_fields": sum(len(r["parsed"]["native_null_fields"]) for r in completed if r["parsed"]),
               "normalization_field_errors": sum(len(r["parsed"]["field_errors"]) for r in completed if r["parsed"]),
               "median_latency_ms": statistics.median(latencies) if latencies else None,
               "historical_baseline_wall_seconds": sum(latencies) / 1000,
               "accuracy_evaluated": False, "labels_accessed": False,
               "request_sha256": request_sha, "source_sha256": request["source_sha256"],
               "g3_status": "pending_evidence_review", "created_at": utc_now()}
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "dev_baseline.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in completed), encoding="utf-8")
    write_json(run_dir / ("replay_summary.json" if args.mode == "replay" else "baseline_summary.json"), summary)
    if hits == 20:
        write_json(run_dir / "replay" / f"{session}.json", {
            "created_at": utc_now(), "model_loaded": False, "new_calls": 0,
            "request_sha256": request_sha, "source_record_ids": [r["record_id"] for r in completed],
        })
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if len(completed) == 20 else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("live", "replay"), default="live")
    parser.add_argument("--dataset-root", type=Path, default=Path("data/development"))
    parser.add_argument("--manifest", type=Path, default=Path("configs/development.manifest.json"))
    parser.add_argument("--config", type=Path, default=Path("configs/phase3.json"))
    parser.add_argument("--review-receipt", type=Path, default=Path("configs/patram.source-review.json"))
    parser.add_argument("--run-dir", type=Path, default=Path("results/phase3-dev-baseline-v1"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/huggingface"))
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as exc:
        failure = {"status": "blocked", "error_code": exc.code if isinstance(exc, SetupError) else "BASELINE_FAILED",
                   "message": str(exc) if isinstance(exc, SetupError) else f"{type(exc).__name__}: inspect setup or dataset",
                   "created_at": utc_now(), "inference_success_claimed": False}
        write_json(args.run_dir / "last_error.json", failure)
        print(json.dumps(failure, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
