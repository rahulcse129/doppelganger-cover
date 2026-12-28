"""Development-only baseline input, provenance, parsing and immutable checkpoint contracts."""

import json
from pathlib import Path

from src.ingest import ingest_document
from src.normalization import parse_output
from src.phase1 import SetupError, canonical, digest, prepare_source_review, write_json


def source_fingerprint():
    names = ("src/patram.py", "src/phase1.py", "src/schema.py", "src/ingest.py",
             "src/normalization.py", "src/baseline.py", "scripts/baseline.py")
    return digest(canonical({name: digest(Path(name).read_bytes()) for name in names}))


def prepare_reviewed_model(config, run_dir, cache_dir, receipt_path):
    receipt = json.loads(Path(receipt_path).read_text(encoding="utf-8"))
    if not receipt.get("reviewed") or receipt.get("revision") != config.revision:
        raise SetupError("SOURCE_REVIEW_REQUIRED", "Prior source review does not match the pinned model")
    snapshot = prepare_source_review(config, Path(run_dir), Path(cache_dir))
    manifest = json.loads((Path(run_dir) / "source_manifest.json").read_text(encoding="utf-8"))
    if manifest["files"] != receipt["files"]:
        raise SetupError("SOURCE_REVIEW_REQUIRED", "Downloaded source differs from the reviewed Phase 1 snapshot")
    destination = Path(run_dir) / "source_review.json"
    if destination.exists() and json.loads(destination.read_text(encoding="utf-8")) != receipt:
        raise SetupError("SOURCE_REVIEW_REQUIRED", "Existing review receipt differs; no receipt overwritten")
    write_json(destination, receipt)
    return snapshot


def load_development(dataset_root, manifest_path, inputs_dir):
    root = Path(dataset_root).resolve()
    spec = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if spec.get("split") != "development" or spec.get("count") != 20:
        raise SetupError("INVALID_DATASET", "This command requires the frozen 20-page development split")
    index = root / "runtime/development/inputs.jsonl"
    if digest(index.read_bytes()) != spec["index_sha256"]:
        raise SetupError("INVALID_DATASET", "Development index differs from the frozen source")
    rows = [json.loads(line) for line in index.read_text(encoding="utf-8").splitlines() if line.strip()]
    if rows != spec["inputs"] or len(rows) != 20:
        raise SetupError("INVALID_DATASET", "Development inputs do not match the pinned manifest")
    seen, sources, images = set(), set(), []
    for row in rows:
        if set(row) != {"document_id", "image_path", "sha256"}:
            raise SetupError("INVALID_DATASET", "Input rows must not contain evaluation metadata")
        path = (root / row["image_path"]).resolve()
        if not path.is_relative_to(root / "runtime/development/images"):
            raise SetupError("INVALID_DATASET", "Image is outside the permitted development directory")
        if row["document_id"] in seen or row["sha256"] in sources:
            raise SetupError("INVALID_DATASET", "Duplicate development document/source")
        seen.add(row["document_id"])
        sources.add(row["sha256"])
        ingested = ingest_document(path, inputs_dir)
        if ingested.original_sha256 != row["sha256"]:
            raise SetupError("INVALID_DATASET", "Development source image checksum differs")
        images.append((row, ingested))
    return spec, images


def checkpoint_key(request_sha, runtime_sha, row, image_sha, slot="baseline"):
    return digest(canonical({"request": request_sha, "runtime": runtime_sha,
                             "document_id": row["document_id"], "original": row["sha256"],
                             "image": image_sha, "slot": slot}))


def read_checkpoint(directory, key, expected):
    path = Path(directory) / f"{key}.json"
    if not path.exists():
        return None
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
        record = envelope["payload"]
        if envelope["payload_sha256"] != digest(canonical(record)):
            raise ValueError("changed payload")
        if record["cache_key"] != key or record.get("origin") != "live_patram":
            raise ValueError("wrong origin")
        if any(record.get(name) != value for name, value in expected.items()):
            raise ValueError("wrong checkpoint identity")
        if record["raw_output"] is not None:
            if record["parsed"] != parse_output(record["raw_output"]):
                raise ValueError("normalization mismatch")
            expected_error = "TIMEOUT" if record.get("timed_out") else record["parsed"]["error"]
            if record["error"] != expected_error:
                raise ValueError("inconsistent error")
        elif record.get("error") is None or record["parsed"] is not None:
            raise ValueError("missing raw response")
    except Exception:
        raise SetupError("INVALID_CACHE", "Checkpoint changed, mismatched, or normalization is inconsistent") from None
    return record
