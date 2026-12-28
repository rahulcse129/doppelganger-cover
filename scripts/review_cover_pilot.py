"""Independently replay an imported pilot using trusted local source, without a model."""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime
import json
import math
from pathlib import Path
import shutil
import statistics
import tempfile

from PIL import Image

from scripts.build_baseline_colab import RUNTIME_FILES as BASELINE_FILES
from scripts.cover_pilot import ENGINE_FILES, engine_fingerprint, load_pilot
from src.baseline import source_fingerprint
from src.cover import Budget, candidate_pool, run_cover
from src.normalization import parse_output
from src.phase1 import canonical, digest, load_inference_config, write_json
from src.shared_inference import SharedInference


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_construction(transform, copies):
    """Rebuild semantics and pixels, retain actual Colab encoding hashes for replay.

    PNG compression can differ across Windows/Linux despite identical Pillow
    versions. This never permits changed decoded pixels, masks or audit fields.
    """
    copies = Path(copies)
    image_path = copies / (transform.test_id + ".png")
    mask_path = copies / (transform.test_id + ".mask.png")
    actual_hash = digest(image_path.read_bytes())
    mask_hash = digest(mask_path.read_bytes())
    for actual_path, expected_path in ((image_path, transform.transformed_path), (mask_path, transform.mask_path)):
        with Image.open(actual_path) as actual, Image.open(expected_path) as expected:
            require(actual.format == "PNG" and getattr(actual, "n_frames", 1) == 1,
                    "Archived construction format differs")
            require(actual.size == expected.size and actual.mode == expected.mode and actual.info == expected.info,
                    "Archived construction dimensions/mode/metadata differ")
            require(actual.tobytes() == expected.tobytes(), "Archived construction pixels differ")
    adapted = replace(transform, transformed_path=str(image_path.resolve()), mask_path=str(mask_path.resolve()),
                      transformed_sha256=actual_hash, mask_sha256=mask_hash)
    audit = json.loads((copies / (transform.test_id + ".json")).read_text(encoding="utf-8"))
    expected = adapted.to_dict()
    for name in ("transformed_path", "mask_path"):
        audit.pop(name, None)
        expected.pop(name, None)
    require(canonical(audit) == canonical(expected), "Archived construction audit differs")
    return adapted, actual_hash != transform.transformed_sha256 or mask_hash != transform.mask_sha256


def review(evidence_root, data_root=Path("data/phase5-pilot")):
    root = Path(evidence_root)
    run = root / "run"
    for name in dict.fromkeys((*BASELINE_FILES, *ENGINE_FILES, "configs/phase5-pilot.json", "configs/phase5-pilot.manifest.json")):
        if name.startswith(("src/", "scripts/", "configs/", "prompts/")):
            require((root / "source" / name).read_bytes() == Path(name).read_bytes(), "Archived source differs: " + name)
    config = load_inference_config(Path("configs/phase3.json"))
    settings = json.loads(Path("configs/phase5-pilot.json").read_text())
    manifest_path = Path("configs/phase5-pilot.manifest.json")
    manifest, inputs = load_pilot(manifest_path, data_root)
    prompt = Path(config.prompt_path).read_text(encoding="utf-8")
    request = {"manifest_sha256": digest(manifest_path.read_bytes()), "settings": settings,
               "config": config.model_dump(mode="json"), "engine_sha256": engine_fingerprint(),
               "prompt_sha256": digest(prompt.encode()), "evidence_mode": "metadata_assisted_diagnostic"}
    require(json.loads((run / "pilot_request.json").read_text()) == request, "Pilot request differs from trusted code/settings")
    runtime = json.loads((run / "pilot_runtime.json").read_text())
    require(runtime["sha256"] == digest(canonical(runtime["identity"])), "Runtime checksum differs")
    identity = runtime["identity"]
    require(identity["gpu"] == "Tesla T4" and identity["precision"] == "4bit", "Expected actual T4 partial-4bit pilot")
    packages = identity["environment"]["packages"]
    require(packages["torch"].split("+")[0] == "2.10.0" and packages["transformers"] == "4.57.6", "Unreviewed GPU software")
    receipt = json.loads(Path("configs/patram.source-review.json").read_text())
    require(json.loads((run / "source_review.json").read_text()) == receipt, "Model source-review receipt differs")
    require(json.loads((run / "source_manifest.json").read_text())["files"] == receipt["files"], "Model source inventory differs")
    sessions = [json.loads(path.read_text()) for path in (run / "sessions").glob("*.json")]
    require(bool(sessions), "No actual model load session")
    for session in sessions:
        load = session["load"]
        require(all(load[name] == identity[name] for name in ("gpu", "precision", "compute_dtype", "cuda_version", "total_memory_bytes")), "Load session differs from runtime")
        require(load["model_class"] and load["processor_class"], "Missing actual loaded class evidence")
    backend = SharedInference(run / "records", {"config": config.model_dump(mode="json"),
                              "reader_sha256": source_fingerprint(), "prompt_sha256": request["prompt_sha256"],
                              "runtime_sha256": runtime["sha256"]}, mode="replay")
    results, record_ids, cache_keys = [], set(), set()
    actual_records, document_rows = [], []
    encoding_variants = 0
    with tempfile.TemporaryDirectory(prefix="cover-review-") as temp:
        temp = Path(temp)
        for row, source, original, context in inputs:
            require(original["model_id"] == config.model_id and original["revision"] == config.revision
                    and original["precision"] == config.precision, "Baseline model configuration differs")
            # Match all bundled prior records/regions/images to the fixed trusted assets.
            for kind in ("image", "baseline", "evidence"):
                exported = root / "source/data/phase5-pilot" / row[kind + "_path"]
                require(digest(exported.read_bytes()) == row[kind + "_sha256"], "Exported pilot asset changed")
            pool = candidate_pool(source, context, original["parsed"]["normalized"], temp / "copies" / row["document_id"], settings["estimated_test_seconds"])
            verified_pool = []
            for candidate in pool:
                transform = candidate.transform
                if transform.validity == "valid":
                    copies = run / "copies" / row["document_id"]
                    adapted, variant = verify_construction(transform, copies)
                    encoding_variants += int(variant)
                    candidate = replace(candidate, transform=adapted)
                verified_pool.append(candidate)
            pool = verified_pool
            journal = temp / "journals" / (row["document_id"] + ".json")
            journal.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run / "journals" / journal.name, journal)
            actual = run_cover(source, original, context, pool, backend, prompt,
                               Budget(settings["max_tests"], settings["max_estimated_seconds"]), journal)
            saved = json.loads((run / "documents" / journal.name).read_text())
            for name in ("audit_version", "document_id", "original_record_id", "original_sha256", "original_raw_output",
                         "original_normalized", "evidence_mode", "inference_identity_sha256", "request_sha256", "risk_version",
                         "fields", "risks", "tests", "skip_reasons", "errors", "stop_reason", "coverage", "trace"):
                require(actual[name] == saved[name], "Deterministic replay differs: " + name)
            for name in ("unique_selected_reads", "estimated_seconds_charged", "historical_measured_seconds", "actual_seconds_overrun"):
                require(actual["budget"][name] == saved["budget"][name], "Budget evidence differs")
            require(not actual["errors"], "Pilot has unresolved inference errors")
            for test in actual["tests"]:
                cache_keys.add(test["cache_key"])
                record_ids.add(test["inference_record_id"])
                actual_records.append(backend.lookup(test["image_sha256"]))
            document_rows.append({"document_id": row["document_id"], "profile": row["profile"],
                                  "selected_reads": actual["budget"]["unique_selected_reads"],
                                  "estimated_seconds": actual["budget"]["estimated_seconds_charged"],
                                  "measured_seconds": actual["budget"]["historical_measured_seconds"],
                                  "stop_reason": actual["stop_reason"]})
            results.append(actual)
    files = {path.stem for path in (run / "records").glob("*.json")}
    require(files == cache_keys and len(record_ids) == len(cache_keys) > 0, "Unaccounted or duplicate follow-up records")
    outcomes = dict(Counter(rel["outcome"] for result in results for test in result["tests"]
                            for evaluation in test["evaluations"] for rel in evaluation["relations"]))
    statuses = dict(Counter(field["status"] for result in results for field in result["fields"].values()))
    followup_seconds = sum(result["budget"]["historical_measured_seconds"] for result in results)
    overruns = sum(result["budget"]["actual_seconds_overrun"] for result in results)
    live = json.loads((run / "pilot_summary.json").read_text())
    replay = json.loads((run / "replay_summary.json").read_text())
    for summary in (live, replay):
        require(summary["completed_documents"] == summary["expected_documents"] == 5, "Incomplete pilot summary")
        require(summary["baseline_records_reused"] == 5 and summary["unique_selected_reads"] == len(cache_keys), "Incorrect summary read counts")
        require(summary["historical_followup_seconds"] == followup_seconds and summary["actual_overrun_documents"] == overruns,
                "Incorrect summary cost totals")
        require(summary["relation_outcomes"] == outcomes and summary["statuses"] == statuses, "Summary outcomes differ")
        require(summary["inference_identity_sha256"] == backend.identity_sha256, "Summary inference identity differs")
    require(replay["new_followup_calls"] == replay["new_warmup_calls"] == 0 and not replay["model_loaded_this_process"], "Replay reported a model read/load")
    require(replay["completed_documents"] == 5 and replay["cache_hits"] == len(cache_keys), "Incomplete replay")
    require(replay["relation_outcomes"] == outcomes and replay["statuses"] == statuses, "Replay aggregate differs")
    require(not replay["errors"] and not replay["release_policy_calibrated"], "Unexpected replay errors or calibrated claim")
    warmups = []
    warmup_identity = {"prompt_sha256": request["prompt_sha256"], "runtime": runtime["sha256"],
                       "config": config.model_dump(mode="json"), "slot": "warmup"}
    for path in (run / "warmup").rglob("*.json"):
        record = SharedInference(path.parent, warmup_identity, mode="replay").lookup(inputs[0][0]["original_sha256"])
        require(record is not None and not record["error"], "Missing or failed warm-up")
        require(path.stem == record["cache_key"] and path.parent.name in {s["session_id"] for s in sessions}, "Warm-up session/key differs")
        warmups.append(record)
    require(len(warmups) == len(sessions), "Unaccounted model-load warm-up")
    all_records = sorted(actual_records + warmups, key=lambda record: record["created_at"])
    last_end = None
    for record in all_records:
        require(not record["error"] and not record["timed_out"] and not record.get("token_limit_reached"), "Unresolved inference failure/truncation")
        end = datetime.fromisoformat(record["created_at"]).timestamp()
        start = end - record["latency_ms"] / 1000
        require(last_end is None or start >= last_end - 0.1, "Inferences overlap or timing is inconsistent")
        last_end = end
        allocated, reserved = record["peak_allocated_bytes"], record["peak_reserved_bytes"]
        require(math.isfinite(allocated) and math.isfinite(reserved) and 0 < allocated <= reserved <= identity["total_memory_bytes"],
                "Invalid peak memory measurements")
    return {"phase": 5, "gate": "passed_for_metadata_assisted_development_pilot", "documents": len(results),
            "followup_records": len(cache_keys), "warmup_records": len(warmups), "source_and_assets_match": True,
            "construction_decoded_pixels_and_masks_match": True,
            "cross_platform_png_encoding_variants": encoding_variants,
            "deterministic_selection_and_decisions": True, "budget_enforcement_verified": True,
            "historical_followup_seconds": followup_seconds,
            "median_followup_seconds": statistics.median(record["latency_ms"] for record in actual_records) / 1000,
            "min_followup_seconds": min(record["latency_ms"] for record in actual_records) / 1000,
            "max_followup_seconds": max(record["latency_ms"] for record in actual_records) / 1000,
            "warmup_seconds": sum(record["latency_ms"] for record in warmups) / 1000,
            "load_download_seconds": sum(session["load"]["load_and_download_seconds"] for session in sessions),
            "peak_allocated_gib": max(record["peak_allocated_bytes"] for record in all_records) / 1024**3,
            "peak_reserved_gib": max(record["peak_reserved_bytes"] for record in all_records) / 1024**3,
            "actual_overrun_documents": overruns, "per_document": document_rows,
            "relation_outcomes": outcomes, "statuses": statuses, "review_new_model_calls": 0,
            "runtime_localization_verified": False, "release_policy_calibrated": False,
            "reliability_gain_established": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("docs/PHASE5_PILOT_REVIEW.json"))
    args = parser.parse_args()
    report = review(args.evidence_root)
    write_json(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
