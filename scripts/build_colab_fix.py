"""Package our corrected adapter and the uploaded source inventory for a live Colab session."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-archive", type=Path, required=True)
    args = parser.parse_args()
    with zipfile.ZipFile(args.source_archive) as archive:
        files = {name: hashlib.sha256(archive.read(name)).hexdigest()
                 for name in sorted(archive.namelist()) if name.endswith(".py")}
    review = {
        "review_type": "static_source_and_inference_api",
        "archive_sha256": hashlib.sha256(args.source_archive.read_bytes()).hexdigest(),
        "files": files,
        "claimed_revision": "02bef1fe7f87ee19288aacca852a7314567e3d96",
        "revision_independently_authenticated": False,
        "findings": [
            "Use tokenizer.apply_chat_template and processor postprocessing as in the official example",
            "Preserve floating vision/adapter weights under experimental 4bit",
            "Use model-supported logits_to_keep=1 to avoid full prompt logits allocation",
        ],
        "limits": "Static review is not a complete security audit, GPU execution, or proof of 4bit compatibility",
    }
    adapter = (ROOT / "src/patram.py").read_text(encoding="utf-8")
    installer = '''"""Install the source-reviewed project adapter in an already configured Colab session.

No model code, weights or inference is executed by this installer.
"""
import hashlib
import importlib
import json
from pathlib import Path
import sys

ADAPTER_SOURCE = ADAPTER_LITERAL
REVIEW = REVIEW_LITERAL


def install(project, snapshot, run_dir):
    project, snapshot, run_dir = map(Path, (project, snapshot, run_dir))
    actual = {str(path.relative_to(snapshot)).replace("\\\\", "/"): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(snapshot.rglob("*.py")) if path.is_file()}
    if actual != REVIEW["files"]:
        raise RuntimeError("Source differs from the reviewed upload; stop and share the current source")
    manifest = json.loads((run_dir / "source_manifest.json").read_text())
    if manifest["revision"] != REVIEW["claimed_revision"]:
        raise RuntimeError("Pinned revision differs from the reviewed setup")
    if (run_dir / "run_config.json").exists():
        raise RuntimeError("An inference run already exists; use a new run directory before changing adapter source")
    (project / "src/patram.py").write_text(ADAPTER_SOURCE, encoding="utf-8")
    importlib.invalidate_caches()
    if "src.patram" in sys.modules:
        importlib.reload(sys.modules["src.patram"])
    from src.phase1 import utc_now, write_json
    write_json(run_dir / "adapter_source_review.json", {
        **REVIEW, "recorded_at": utc_now(),
        "adapter_sha256": hashlib.sha256(ADAPTER_SOURCE.encode()).hexdigest(),
    })
    print("Adapter updated; all reviewed Python-source hashes match.")
    print("Set SOURCE_CODE_AND_RECIPE_REVIEWED = True and run section 6, then sections 7 and 8.")


def restore_for_replay(project, run_dir):
    """Restore only the adapter whose full source fingerprint matches the saved run."""
    project, run_dir = map(Path, (project, run_dir))
    request = json.loads((run_dir / "run_config.json").read_text())
    receipt = json.loads((run_dir / "adapter_source_review.json").read_text())
    adapter_bytes = ADAPTER_SOURCE.encode("utf-8")
    adapter_sha = hashlib.sha256(adapter_bytes).hexdigest()
    if receipt.get("adapter_sha256") != adapter_sha:
        raise RuntimeError("This adapter is not the one reviewed for your saved run; no files changed")
    hashes = {"patram.py": adapter_sha}
    for name in ("phase1.py", "schema.py"):
        hashes[name] = hashlib.sha256((project / "src" / name).read_bytes()).hexdigest()
    hashes["phase1_infer.py"] = hashlib.sha256((project / "scripts/phase1_infer.py").read_bytes()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":"),
                                           allow_nan=False).encode()).hexdigest()
    if request.get("adapter_sha256") != fingerprint:
        raise RuntimeError("Other source files also differ from the saved run; no files changed. Share last_error.json")
    (project / "src/patram.py").write_bytes(adapter_bytes)
    importlib.invalidate_caches()
    print("Exact saved-run adapter restored. Inference records and run configuration were not changed.")
    print("Rerun section 11 only; do not rerun section 1 or section 8.")
'''
    installer = installer.replace("ADAPTER_LITERAL", repr(adapter)).replace("REVIEW_LITERAL", repr(review))
    path = ROOT / "notebooks/phase1_adapter_fix.py"
    path.write_text(installer, encoding="utf-8")
    (ROOT / "docs/PATRAM_SOURCE_REVIEW.json").write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"installer": str(path), "reviewed_python_files": len(files)}))


if __name__ == "__main__":
    main()
