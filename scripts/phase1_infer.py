"""Real Patram smoke/profile proof with immutable checkpoints and offline replay."""

import argparse
import json
import os
from pathlib import Path
import statistics
import sys
import uuid

from src.phase1 import (
    SetupError, canonical, digest, environment_record, load_inference_config,
    load_record, make_cache_key, preflight, save_record, strict_invoice, utc_now,
    write_json,
)
from src.schema import Invoice


def adapter_fingerprint() -> str:
    paths = [Path("src") / name for name in ("patram.py", "phase1.py", "schema.py")]
    paths.append(Path(__file__))
    return digest(canonical({p.name: digest(p.read_bytes()) for p in paths}))


def plan_calls(images: list[Path], runs: int) -> list[tuple[str, Path]]:
    return [(f"smoke/{i}", path) for i, path in enumerate(images)] + [
        (f"profile/{i}", images[i % len(images)]) for i in range(runs)
    ]


def identity(config, prompt_sha, image_sha, runtime_sha, slot):
    key = make_cache_key(image_sha, prompt_sha, config, runtime_sha, slot)
    return key, {"image_sha256": image_sha, "prompt_sha256": prompt_sha,
                 "revision": config.revision, "runtime_sha256": runtime_sha, "slot": slot}


def infer_and_save(reader, path, prompt, config, runtime_sha, slot, records_dir, session_id):
    key, expected = identity(config, digest(prompt.encode()), digest(path.read_bytes()), runtime_sha, slot)
    response = reader.extract(path, prompt)
    error = "TIMEOUT" if response["timed_out"] else None
    normalized = None
    if error is None:
        try:
            normalized = strict_invoice(response["raw_output"]).model_dump(mode="json")
        except Exception:
            error = "INVALID_JSON"
    record = {
        **expected, **response, "cache_key": key, "record_id": str(uuid.uuid4()),
        "created_at": utc_now(), "session_id": session_id, "origin": "live_patram",
        "model_id": config.model_id, "precision": reader.precision,
        "error": error, "normalized": normalized,
    }
    save_record(records_dir, record)
    print(json.dumps({"slot": slot, "record_id": record["record_id"],
                      "latency_ms": response["latency_ms"], "error": error}), flush=True)
    return record


def summarize(records, run_dir, images_dir, config, runtime, session_id, cache_hits, new_calls):
    smoke = [r for r in records if r["slot"].startswith("smoke/")]
    profile = [r for r in records if r["slot"].startswith("profile/")]
    errors = [{"slot": r["slot"], "error": r["error"], "record_id": r["record_id"]}
              for r in records if r["error"] is not None]
    checks = []
    label_path = images_dir / "labels.evaluation-only.json"
    # Labels are used only AFTER reader calls. They are never reader inputs.
    if label_path.exists():
        labels = {item["image_sha256"]: item for item in json.loads(label_path.read_text())}
        for record in smoke:
            label = labels.get(record["image_sha256"])
            if label and record["normalized"] is not None:
                expected = Invoice.model_validate(label["truth"]).model_dump()
                actual = Invoice.model_validate(record["normalized"]).model_dump()
                checks.append({"document_id": label["document_id"],
                               "record_id": record["record_id"],
                               "matching_fields": [key for key in expected if expected[key] == actual[key]],
                               "mismatching_fields": [key for key in expected if expected[key] != actual[key]]})
    blockers = []
    if len(smoke) != 3 or any(r["error"] is not None for r in smoke):
        blockers.append("Need three actual valid JSON smoke outputs")
    if len(profile) != config.profile_runs or any(r["error"] is not None for r in profile):
        blockers.append("Need ten or more actual successful warmed profile calls")
    if any(c["mismatching_fields"] for c in checks):
        blockers.append("Inspect smoke label disagreements, including null behavior")
    blockers.append("Human inspection of all three source/output pairs must be recorded")
    blockers.append("Restart runtime and execute replay-only verification")
    latencies = [r["latency_ms"] for r in profile]
    report = {
        "phase": 1, "g1_status": "pending_evidence_review" if not errors else "blocked",
        "session_id": session_id, "process_id": os.getpid(), "created_at": utc_now(),
        "model_id": config.model_id, "revision": config.revision,
        "runtime": runtime, "completed_smoke_calls": len(smoke),
        "completed_profile_calls": len(profile), "new_calls_this_process": new_calls,
        "cache_hits_this_process": cache_hits, "errors": errors, "smoke_comparisons": checks,
        "median_profile_latency_ms": statistics.median(latencies) if latencies else None,
        "total_profile_synchronized_wall_seconds": sum(latencies) / 1000,
        "total_profile_generation_wall_seconds": sum(r["generation_ms"] for r in profile) / 1000,
        "peak_allocated_bytes": max((r["peak_allocated_bytes"] for r in records), default=None),
        "peak_reserved_bytes": max((r["peak_reserved_bytes"] for r in records), default=None),
        "blockers": blockers,
        "not_held_out_evaluation": True,
    }
    write_json(run_dir / "gpu_profile.json", report)
    return report


def execute(args) -> int:
    config = load_inference_config(args.config)
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    images = sorted(args.images_dir.glob("setup-*.png"))
    if len(images) != 3:
        raise SetupError("INVALID_FILE", "Generate exactly three setup images with scripts.prepare_smoke")
    source = {"config": config.model_dump(), "prompt_sha256": digest(prompt.encode()),
              "images": {p.name: digest(p.read_bytes()) for p in images},
              "adapter_sha256": adapter_fingerprint()}
    args.run_dir.mkdir(parents=True, exist_ok=True)
    request_file = args.run_dir / "run_config.json"
    if request_file.exists():
        if json.loads(request_file.read_text()) != source:
            raise SetupError("RUN_CONFIG_CHANGED", "Use a new run directory after changing config, prompt, images or adapter")
    elif args.replay_only:
        raise SetupError("CACHE_MISS", "No original run configuration exists")
    else:
        write_json(request_file, source)
    session_id = str(uuid.uuid4())
    runtime_file = args.run_dir / "runtime.json"
    runtime = json.loads(runtime_file.read_text()) if runtime_file.exists() else None
    if runtime and runtime["sha256"] != digest(canonical(runtime["identity"])):
        raise SetupError("INVALID_CACHE", "Runtime fingerprint was changed")
    plan = plan_calls(images, config.profile_runs)
    records_dir = args.run_dir / "records"
    records = []
    if runtime:
        for slot, path in plan:
            key, expected = identity(config, digest(prompt.encode()), digest(path.read_bytes()), runtime["sha256"], slot)
            records.append(load_record(records_dir, key, expected))
    else:
        records = [None] * len(plan)
    hits = sum(r is not None for r in records)
    if args.replay_only and hits != len(plan):
        raise SetupError("CACHE_MISS", "Replay requires every genuine smoke/profile checkpoint")
    new_calls = 0
    if hits < len(plan):
        report = preflight(args.cache_dir)
        write_json(args.run_dir / "environment_preflight.json", report)
        if report["blockers"]:
            raise SetupError("SETUP_BLOCKED", "; ".join(report["blockers"]))
        from src.patram import PatramReader
        reader = PatramReader(config, args.run_dir, args.cache_dir)
        print(json.dumps({"stage": "loading_pinned_patram", "revision": config.revision}), flush=True)
        loaded = reader.load()
        current = {"environment": environment_record(), "gpu": loaded["gpu"],
                   "total_memory_bytes": loaded["total_memory_bytes"], "precision": loaded["precision"],
                   "compute_dtype": loaded["compute_dtype"], "cuda_version": loaded["cuda_version"],
                   "adapter_sha256": source["adapter_sha256"]}
        fresh_runtime = {"identity": current, "sha256": digest(canonical(current))}
        if runtime and fresh_runtime != runtime:
            raise SetupError("RUNTIME_CHANGED", "Use a new run directory for a changed GPU, precision or environment")
        runtime = fresh_runtime
        write_json(runtime_file, runtime)
        write_json(args.run_dir / "sessions" / f"{session_id}.json", {
            "session_id": session_id, "created_at": utc_now(), "load": loaded,
        })
        # A fresh process always warms up before measuring incomplete work.
        warmup = infer_and_save(reader, images[0], prompt, config, runtime["sha256"],
                                f"warmup/{session_id}", records_dir, session_id)
        new_calls += 1
        if warmup["error"] == "TIMEOUT":
            raise SetupError("TIMEOUT", "Warm-up exceeded its time budget; checkpoint retained")
        for index, (slot, path) in enumerate(plan):
            if records[index] is not None:
                continue
            if slot.startswith("profile/") and any(r and r["error"] for r in records[:3]):
                break
            records[index] = infer_and_save(reader, path, prompt, config, runtime["sha256"],
                                           slot, records_dir, session_id)
            new_calls += 1
            if records[index]["error"] == "TIMEOUT":
                break
    complete_records = [r for r in records if r is not None]
    summary = summarize(complete_records, args.run_dir, args.images_dir, config,
                        runtime, session_id, hits, new_calls)
    if hits == len(plan):
        write_json(args.run_dir / "resume" / f"{session_id}.json", {
            "mode": "replay_only" if args.replay_only else "all_cache_hits",
            "process_id": os.getpid(), "created_at": utc_now(),
            "model_loaded": False, "new_calls": 0,
            "source_record_ids": [r["record_id"] for r in records],
        })
    print(json.dumps(summary, indent=2), flush=True)
    return 2 if summary["errors"] or len(complete_records) != len(plan) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/phase1.json"))
    parser.add_argument("--images-dir", type=Path, default=Path("data/generated/phase1-smoke"))
    parser.add_argument("--run-dir", type=Path, default=Path("results/phase1"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/huggingface"))
    parser.add_argument("--replay-only", action="store_true")
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as exc:
        # Avoid persisting library exceptions/tracebacks that might include auth
        # headers or gated request details. Keep safe, useful known failures.
        code = exc.code if isinstance(exc, SetupError) else "MODEL_LOAD_FAILED"
        message = str(exc) if isinstance(exc, SetupError) else f"{type(exc).__name__}: inspect pinned recipe and runtime"
        failure = {"status": "blocked", "error_code": code, "message": message,
                   "created_at": utc_now(), "inference_success_claimed": False}
        write_json(args.run_dir / "last_error.json", failure)
        print(json.dumps(failure, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
