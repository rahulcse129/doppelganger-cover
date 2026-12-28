"""Locally verify and score uploaded development baseline records. Never used by the reader."""

import argparse
import json
import math
from pathlib import Path
import statistics

from src.baseline import checkpoint_key, read_checkpoint, source_fingerprint
from src.phase1 import canonical, digest, write_json
from src.schema import FieldId, Invoice


def compare_fields(parsed, label):
    """Score reviewed normalization without crediting invalid nulls as abstention."""
    truth = Invoice.model_validate(label["truth"]).model_dump()
    prediction = Invoice.model_validate(parsed["normalized"]).model_dump() if parsed["normalized"] else None
    matches, mismatches = [], []
    absent = observed = hallucinations = 0
    for field in (item.value for item in FieldId):
        invalid = field in parsed["field_errors"] and parsed["field_errors"][field]["code"] != "AMBIGUOUS_DATE"
        matched = prediction is not None and not invalid and prediction[field] == truth[field]
        (matches if matched else mismatches).append(field)
        if label["answerability"][field] == "absent":
            absent += 1
            if prediction is not None:
                observed += 1
                hallucinations += field not in parsed["native_null_fields"]
    return {"matching_fields": matches, "mismatching_fields": mismatches,
            "absent": absent, "observed_absent": observed, "hallucinations": hallucinations}


def evaluate(run_dir, dataset_root, manifest_path=Path("configs/development.manifest.json")):
    run_dir, dataset_root = Path(run_dir), Path(dataset_root)

    def read(name):
        return json.loads((run_dir / name).read_text(encoding="utf-8"))

    def require(condition, reason):
        if not condition:
            raise ValueError(reason)

    spec = json.loads(Path(manifest_path).read_text())
    request, runtime = read("request.json"), read("runtime.json")
    require(request["split"] == "development" and request["inputs"] == spec["inputs"], "Wrong or incomplete development request")
    require(request["dataset_sha256"] == spec["dataset_sha256"], "Dataset pin differs")
    require(request["source_sha256"] == source_fingerprint(), "Baseline code differs from the saved run")
    require(request["manifest_sha256"] == digest(Path(manifest_path).read_bytes()), "Development manifest changed")
    require(request["prompt_sha256"] == digest(Path(request["config"]["prompt_path"]).read_bytes()), "Prompt changed")
    receipt = json.loads(Path("configs/patram.source-review.json").read_text())
    require(read("source_review.json") == receipt, "Model source review differs")
    require(runtime["sha256"] == digest(canonical(runtime["identity"])), "Runtime identity changed")
    require(request["config"]["revision"] == receipt["revision"], "Model revision differs from reviewed source")
    labels_path = dataset_root / "evaluation/development/truth.jsonl"
    frozen = json.loads(Path("configs/morphbench-india-v1.freeze.json").read_text())
    require(digest(labels_path.read_bytes()) == frozen["files"]["evaluation/development/truth.jsonl"], "Development truth changed")
    labels = {row["document_id"]: row for row in map(json.loads, labels_path.read_text().splitlines())}
    request_sha = digest(canonical(request))
    records, details = [], []
    correct = native_nulls = review_fields = parse_failures = hallucinations = absent = observed_absent = 0
    for row in spec["inputs"]:
        source = dataset_root / row["image_path"]
        require(digest(source.read_bytes()) == row["sha256"], "Original development image changed")
        expected = {"request_sha256": request_sha, "runtime_sha256": runtime["sha256"],
                    "document_id": row["document_id"], "original_sha256": row["sha256"],
                    "image_sha256": row["sha256"], "slot": "baseline",
                    "model_id": request["config"]["model_id"], "revision": receipt["revision"],
                    "precision": runtime["identity"]["precision"]}
        key = checkpoint_key(request_sha, runtime["sha256"], row, row["sha256"])
        record = read_checkpoint(run_dir / "records", key, expected)
        require(record is not None, "Missing original baseline checkpoint")
        require(record["raw_output"] is not None and not record["timed_out"], "Failed/timed-out call needs review")
        require(math.isfinite(record["latency_ms"]) and record["latency_ms"] > 0, "Invalid measured latency")
        records.append(record)
        parsed = record["parsed"]
        parse_failures += parsed["error"] is not None
        native_nulls += len(parsed["native_null_fields"])
        review_fields += len(parsed["field_errors"])
        scored = compare_fields(parsed, labels[row["document_id"]])
        correct += len(scored["matching_fields"])
        absent += scored["absent"]
        observed_absent += scored["observed_absent"]
        hallucinations += scored["hallucinations"]
        details.append({"document_id": row["document_id"], "record_id": record["record_id"],
                        "matching_fields": scored["matching_fields"], "mismatching_fields": scored["mismatching_fields"],
                        "parse_error": parsed["error"], "field_errors": parsed["field_errors"]})
    ids = {r["record_id"] for r in records}
    require(len(ids) == 20, "Duplicate baseline record IDs")
    replays = [json.loads(p.read_text()) for p in (run_dir / "replay").glob("*.json")]
    require(any(r["model_loaded"] is False and r["new_calls"] == 0 and r["request_sha256"] == request_sha
                and set(r["source_record_ids"]) == ids for r in replays), "Complete zero-call replay proof missing")
    return {"phase": 3, "g3_status": "passed", "split": "development", "documents": 20,
            "fields": 180, "correct_normalized_fields": correct, "normalized_exact_match": correct / 180,
            "parse_failures": parse_failures, "normalization_review_fields": review_fields,
            "native_null_fields": native_nulls, "absent_fields": absent,
            "absent_fields_with_parseable_response": observed_absent,
            "non_null_originals_on_absent_fields": hallucinations,
            "absent_hallucination_rate": hallucinations / observed_absent if observed_absent else None,
            "absent_hallucination_denominator_excludes_invalid_json": True,
            "median_latency_seconds": statistics.median(r["latency_ms"] for r in records) / 1000,
            "measured_baseline_wall_seconds": sum(r["latency_ms"] for r in records) / 1000,
            "replay_new_calls": 0, "runtime": runtime["identity"], "per_document": details,
            "not_held_out_evaluation": True, "not_selective_release_policy": True,
            "null_normalization_is_not_native_abstention": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, default=Path("data/generated/morphbench-india-v1"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate(args.run_dir, args.dataset_root)
    write_json(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
