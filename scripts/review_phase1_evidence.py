"""Independently validate imported Phase 1 artifacts without model execution."""

import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import statistics

from scripts.check_phase1 import check_gate
from scripts.phase1_infer import adapter_fingerprint
from src.phase1 import canonical, digest, load_record, strict_invoice, write_json
from src.schema import Invoice


def review_evidence(root: Path) -> dict:
    run = root / "run"

    def read(name):
        return json.loads((run / name).read_text(encoding="utf-8"))

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    gate = check_gate(run)
    require(gate["g1_status"] == "passed", f"Gate failed: {gate['blockers']}")
    request, runtime, profile = read("run_config.json"), read("runtime.json"), read("gpu_profile.json")
    require(runtime["sha256"] == digest(canonical(runtime["identity"])), "Runtime digest mismatch")
    require(request["adapter_sha256"] == adapter_fingerprint(), "Current project source differs from original run")
    require(runtime["identity"]["adapter_sha256"] == request["adapter_sha256"], "Source identity mismatch")
    require(request["prompt_sha256"] == digest(Path(request["config"]["prompt_path"]).read_bytes()), "Prompt mismatch")

    reviewed = json.loads(Path("docs/PATRAM_SOURCE_REVIEW.json").read_text(encoding="utf-8"))
    source, manifest, receipt = read("source_review.json"), read("source_manifest.json"), read("adapter_source_review.json")
    require(source["files"] == manifest["files"], "Reviewed source inventory differs from the download manifest")
    require(source["revision"] == manifest["revision"] == request["config"]["revision"], "Model pin mismatch")
    require(receipt["files"] == reviewed["files"], "Source differs from the user-uploaded reviewed Python")
    require(all(source["files"].get(name) == sha for name, sha in reviewed["files"].items()), "Python source hash mismatch")
    require(receipt["adapter_sha256"] == digest(Path("src/patram.py").read_bytes()), "Adapter review receipt mismatch")

    labels = json.loads((root / "smoke-images/labels.evaluation-only.json").read_text())
    require(len(labels) == 3 and len(request["images"]) == 3, "Three smoke sources required")
    for name, sha in request["images"].items():
        require(digest((root / "smoke-images" / name).read_bytes()) == sha, f"Image checksum mismatch: {name}")
    truth_by_hash = {label["image_sha256"]: label for label in labels}
    require(set(truth_by_hash) == set(request["images"].values()), "Label/source hash mismatch")

    records = []
    for path in sorted((run / "records").glob("*.json")):
        record = load_record(run / "records", path.stem, {})
        require(record["error"] is None, f"Failed inference: {record['slot']}")
        require(record["revision"] == source["revision"], "Record model pin mismatch")
        require(record["runtime_sha256"] == runtime["sha256"], "Record runtime mismatch")
        require(record["prompt_sha256"] == request["prompt_sha256"], "Record prompt mismatch")
        require(record["model_id"] == request["config"]["model_id"], "Record model ID mismatch")
        require(record["precision"] == runtime["identity"]["precision"], "Record precision mismatch")
        require(not record["timed_out"] and not record["token_limit_reached"], "Truncated or timed-out output")
        for name in ("latency_ms", "generation_ms", "peak_allocated_bytes", "peak_reserved_bytes"):
            require(math.isfinite(record[name]) and record[name] > 0, f"Invalid measurement: {name}")
        require(record["generation_ms"] <= record["latency_ms"], "Generation cost exceeds total cost")
        require(record["peak_allocated_bytes"] <= record["peak_reserved_bytes"], "Allocated memory exceeds reserve")
        require(record["peak_reserved_bytes"] <= runtime["identity"]["total_memory_bytes"], "Peak exceeds GPU memory")
        records.append(record)
    require(len({r["record_id"] for r in records}) == len(records), "Duplicate inference record ID")
    smoke = sorted((r for r in records if r["slot"].startswith("smoke/")), key=lambda r: r["slot"])
    measured = [r for r in records if r["slot"].startswith("profile/")]
    warmup = [r for r in records if r["slot"].startswith("warmup/")]
    require(len(smoke) == 3 and len(measured) == 10 and len(warmup) == 1, "Unexpected live call counts")
    correct, nulls = 0, 0
    for record in smoke:
        truth = Invoice.model_validate(truth_by_hash[record["image_sha256"]]["truth"]).model_dump()
        prediction = strict_invoice(record["raw_output"]).model_dump()
        require(prediction == truth, f"Smoke mismatch: {record['slot']}")
        correct += len(truth)
        nulls += sum(value is None for value in truth.values())
    for record in measured:
        require(strict_invoice(record["raw_output"]) == Invoice.model_validate(
            truth_by_hash[record["image_sha256"]]["truth"]), "Profile output changed from expected smoke values")
    timings = [r["latency_ms"] for r in measured]
    median_ms = statistics.median(timings)
    total_seconds = sum(timings) / 1000
    require(math.isclose(median_ms, profile["median_profile_latency_ms"], abs_tol=1e-6), "Median timing mismatch")
    require(math.isclose(total_seconds, profile["total_profile_synchronized_wall_seconds"], abs_tol=1e-6), "Total timing mismatch")
    require(math.isclose(sum(r["generation_ms"] for r in measured) / 1000,
                         profile["total_profile_generation_wall_seconds"], abs_tol=1e-6), "Generation timing mismatch")
    for record in records:
        session = read(f"sessions/{record['session_id']}.json")
        require(session["load"]["precision"] == record["precision"], "Load-session precision mismatch")
        require(datetime.fromisoformat(record["created_at"]) > datetime.fromisoformat(session["created_at"]), "Record predates model load")
    replays = [json.loads(path.read_text()) for path in (run / "resume").glob("*.json")]
    require(any(r["mode"] == "replay_only" and r["new_calls"] == 0 and r["model_loaded"] is False
                and datetime.fromisoformat(r["created_at"]) > max(datetime.fromisoformat(x["created_at"]) for x in records)
                for r in replays), "No later zero-call replay")
    last_error = read("last_error.json") if (run / "last_error.json").exists() else None
    superseded = bool(last_error and any(datetime.fromisoformat(r["created_at"]) > datetime.fromisoformat(last_error["created_at"])
                                      for r in replays))
    return {
        "phase": 1, "g1_status": "passed", "verification": "independently_recomputed_from_uploaded_records",
        "model_id": request["config"]["model_id"], "revision": source["revision"],
        "gpu": runtime["identity"]["gpu"], "precision": runtime["identity"]["precision"],
        "recorded_compute_dtype": runtime["identity"]["compute_dtype"],
        "python": runtime["identity"]["environment"]["python"],
        "live_calls": len(records), "warmup_calls": len(warmup), "smoke_calls": len(smoke),
        "profile_calls": len(measured), "correct_smoke_fields": correct, "correct_null_fields": nulls,
        "median_profile_seconds": median_ms / 1000, "min_profile_seconds": min(timings) / 1000,
        "max_profile_seconds": max(timings) / 1000, "total_profile_seconds": total_seconds,
        "total_all_inference_seconds": sum(r["latency_ms"] for r in records) / 1000,
        "peak_allocated_gib": max(r["peak_allocated_bytes"] for r in records) / 1024**3,
        "peak_reserved_gib": max(r["peak_reserved_bytes"] for r in records) / 1024**3,
        "restart_replay_verified": True, "replay_new_calls": 0,
        "historical_error_superseded_by_replay": superseded,
        "source_fingerprint": request["adapter_sha256"],
        "not_held_out_evaluation": True,
        "limits": ["Three fixed synthetic pages only", "Quantization competition eligibility unconfirmed",
                   "Recorded BF16 compute does not establish native hardware BF16 execution",
                   "Checks establish internal consistency of uploaded evidence, not independent authentication of a remote run"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = review_evidence(args.evidence_dir)
    write_json(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
