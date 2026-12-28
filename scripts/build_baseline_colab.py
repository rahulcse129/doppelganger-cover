"""Build a development-only Colab baseline notebook with embedded runtime source/images."""

import base64
import ast
from io import BytesIO
import json
from pathlib import Path
import zipfile

from scripts.build_colab import code, markdown
from src.phase1 import digest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_FILES = (
    "requirements-colab.lock.txt", "requirements-colab-py313.lock.txt",
    "configs/phase3.json", "configs/development.manifest.json", "configs/patram.source-review.json",
    "prompts/invoice.v1.txt", "src/__init__.py", "src/schema.py", "src/phase1.py",
    "src/patram.py", "src/ingest.py", "src/normalization.py", "src/baseline.py",
    "scripts/__init__.py", "scripts/baseline.py",
)


def embedded_assets():
    """Read frozen assets from the existing tracked notebook without executing a cell."""
    path = ROOT / "notebooks/phase3_colab.ipynb"
    if not path.exists():
        return {}
    notebook = json.loads(path.read_text(encoding="utf-8"))
    tree = ast.parse("".join(notebook["cells"][1]["source"]))
    encoded = next(node.value.value for node in ast.walk(tree)
                   if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                   and any(isinstance(target, ast.Name) and target.id == "BUNDLE" for target in node.targets))
    with zipfile.ZipFile(BytesIO(base64.b64decode(encoded))) as archive:
        return {name: archive.read(name) for name in archive.namelist()
                if name.startswith("data/development/runtime/development/")}


def bundle_source(dataset_root=None):
    buffer = BytesIO()
    spec = json.loads((ROOT / "configs/development.manifest.json").read_text())
    dataset = Path(dataset_root) if dataset_root is not None else ROOT / "data/generated/morphbench-india-v1"
    sources = {name: (ROOT / name).read_bytes() for name in RUNTIME_FILES}
    stored = None

    def read_asset(relative):
        nonlocal stored
        path = dataset / relative
        if path.exists():
            return path.read_bytes()
        if stored is None:
            stored = embedded_assets()
        if "data/development/" + relative not in stored:
            raise ValueError("Frozen development asset missing; restore the dataset or tracked baseline notebook")
        return stored["data/development/" + relative]

    index_bytes = read_asset("runtime/development/inputs.jsonl")
    if digest(index_bytes) != spec["index_sha256"]:
        raise ValueError("Frozen development index changed")
    sources["data/development/runtime/development/inputs.jsonl"] = index_bytes
    for row in spec["inputs"]:
        data = read_asset(row["image_path"])
        if digest(data) != row["sha256"]:
            raise ValueError("Frozen development image changed")
        sources["data/development/" + row["image_path"]] = data
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(sources.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


def build_notebook():
    bundle = bundle_source()
    payload = base64.b64encode(bundle).decode("ascii")
    cells = [markdown('''
        # Phase 3 — development-only Patram baseline

        This notebook embeds the verified adapter and only the **20 development
        invoices** from the frozen Phase 2 dataset. It includes no calibration
        pages, held-out pages, labels or source boxes. It has no model outputs yet.

        Open in a Python 3.12/3.13 T4 GPU runtime. Reuse your existing HF_TOKEN in
        Colab Secrets and enable notebook access. The model pin, prompt and partial
        4-bit strategy are the Phase 1 configuration; the exact reviewed source is
        matched automatically against the prior review receipt before execution.

        Run the six cells in order, one at a time. An initial run requests one
        warm-up plus 20 original-image reads, without counterfactuals or retries.
        Phase 1's 35-second median suggests roughly 12 minutes for 20 reads plus
        load/warm-up, but these different layouts may take longer. Nothing here
        buys compute. Checkpoints use a new Drive folder and never change Phase 1.
    '''), code(f'''
        # 1. Restore the exact baseline source and development images.
        import base64, io, json, os, pathlib, subprocess, sys, uuid, zipfile
        PROJECT = pathlib.Path("/content/doppelganger-cover-phase3")
        PROJECT.mkdir(parents=True, exist_ok=True)
        if "BASELINE_NOTEBOOK_SESSION" not in globals():
            BASELINE_NOTEBOOK_SESSION = str(uuid.uuid4())
        BUNDLE = "{payload}"
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(BUNDLE))) as archive:
            for entry in archive.infolist():
                target = (PROJECT / entry.filename).resolve()
                if not target.is_relative_to(PROJECT.resolve()) or entry.file_size > 2_000_000:
                    raise RuntimeError("Unsafe embedded source path or size")
                data = archive.read(entry)
                if target.exists() and target.read_bytes() != data:
                    raise RuntimeError("Existing baseline source differs; keep its run intact and use a new project directory")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    target.write_bytes(data)
        os.chdir(PROJECT)
        if str(PROJECT) not in sys.path:
            sys.path.insert(0, str(PROJECT))
        os.environ["HF_HOME"] = "/content/.cache/huggingface"
        print("Development-only source restored; Phase 1 project/results remain untouched.")
    '''), code('''
        # 2. Reuse installed pinned dependencies; install only if missing/different.
        import importlib.metadata as metadata
        import shutil
        if sys.version_info[:2] not in ((3, 12), (3, 13)):
            raise RuntimeError("Use Python 3.12 or 3.13")
        if not shutil.which("nvidia-smi"):
            raise RuntimeError("Select an NVIDIA GPU runtime")
        subprocess.run(["nvidia-smi"], check=True)
        lock = "requirements-colab-py313.lock.txt" if sys.version_info[:2] == (3, 13) else "requirements-colab.lock.txt"
        missing = []
        for line in pathlib.Path(lock).read_text().splitlines():
            if "==" not in line or line.lstrip().startswith("#"):
                continue
            name, expected = line.strip().split("==", 1)
            try:
                actual = metadata.version(name).split("+")[0]
            except metadata.PackageNotFoundError:
                actual = None
            if actual != expected:
                missing.append(name)
        if missing:
            print("Installing pinned dependencies for:", missing)
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", lock])
            print("If Colab requests a session restart, restart and rerun cells 1–3.")
        else:
            print("Pinned dependencies already installed; no installation needed.")
    '''), code('''
        # 3. Secrets, independent Drive run folder and exact prior source review.
        from google.colab import userdata, drive
        try:
            os.environ["HF_TOKEN"] = userdata.get("HF_TOKEN")
        except Exception:
            raise RuntimeError("Enable this notebook's access to HF_TOKEN in Colab Secrets") from None
        if not os.environ.get("HF_TOKEN"):
            raise RuntimeError("HF_TOKEN secret is empty")
        drive.mount("/content/drive")
        RUN_DIR = pathlib.Path("/content/drive/MyDrive/DoppelgangerCOVER/phase3-dev-baseline-v1")
        CACHE_DIR = pathlib.Path("/content/.cache/huggingface")
        from src.phase1 import load_inference_config, preflight, write_json
        from src.baseline import load_development, prepare_reviewed_model
        CONFIG = load_inference_config(PROJECT / "configs/phase3.json")
        setup = preflight(CACHE_DIR)
        print(json.dumps(setup, indent=2))  # Token presence only; no secret values.
        if setup["blockers"]:
            raise RuntimeError("Resolve setup blockers before inference")
        SNAPSHOT = prepare_reviewed_model(CONFIG, RUN_DIR, CACHE_DIR, PROJECT / "configs/patram.source-review.json")
        manifest, inputs = load_development(PROJECT / "data/development", PROJECT / "configs/development.manifest.json", RUN_DIR / "inputs")
        print("Reviewed model source matches. Development images verified:", len(inputs))
    '''), code('''
        # 4. Run the actual baseline: one warm-up + 20 development reads initially.
        # Checkpoints are saved immediately. Rerunning reuses completed records.
        command = [sys.executable, "-m", "scripts.baseline", "--mode", "live",
                   "--run-dir", str(RUN_DIR), "--cache-dir", str(CACHE_DIR)]
        completed = subprocess.run(command, timeout=5400)
        if completed.returncode:
            error = RUN_DIR / "last_error.json"
            if error.exists():
                print(error.read_text())
            raise RuntimeError("Baseline incomplete; keep existing checkpoints and share the error")
        print((RUN_DIR / "baseline_summary.json").read_text())
        print("Normalization errors/native nulls are preserved. No accuracy score is computed without labels.")
    '''), code('''
        # 5. Verify zero-call replay in a fresh process; no model loading.
        command = [sys.executable, "-m", "scripts.baseline", "--mode", "replay",
                   "--run-dir", str(RUN_DIR), "--cache-dir", str(CACHE_DIR)]
        completed = subprocess.run(command, timeout=120)
        if completed.returncode:
            error = RUN_DIR / "last_error.json"
            print(error.read_text() if error.exists() else "Replay worker failed")
            raise RuntimeError("Replay failed; preserve records and share the error")
        print((RUN_DIR / "replay_summary.json").read_text())
        # To resume after a session restart: rerun cells 1–3, then this cell.
        # Cell 1 validates source and never overwrites a modified file.
    '''), code('''
        # 6. Download evidence for independent local development-label evaluation.
        # Run this even after a failed/partial baseline so completed work is retained.
        from google.colab import files
        output = PROJECT / "phase3-development-evidence.zip"
        source_names = [p for folder in ("src", "scripts", "configs", "prompts")
                        for p in (PROJECT / folder).rglob("*")
                        if p.is_file() and "__pycache__" not in p.parts]
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in RUN_DIR.rglob("*"):
                if path.is_file():
                    archive.write(path, "run/" + path.relative_to(RUN_DIR).as_posix())
            for path in source_names:
                archive.write(path, "source/" + path.relative_to(PROJECT).as_posix())
        files.download(str(output))
    '''), markdown('''
        Upload **phase3-development-evidence.zip** back to the project for verification
        against development labels. G3 stays pending until actual records and replay
        are inspected. Twenty development pages do not establish held-out performance
        or COVER gains. Do not run the calibration or held-out splits in this notebook.
    ''')]
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {
        "colab": {"name": "phase3_colab.ipynb", "provenance": []}, "accelerator": "GPU",
        "kernelspec": {"name": "python3", "display_name": "Python 3"}, "language_info": {"name": "python"}},
        "cells": [{**cell, "id": f"phase3-{i:02}"} for i, cell in enumerate(cells)]}


def main():
    notebook = ROOT / "notebooks/phase3_colab.ipynb"
    notebook.write_text(json.dumps(build_notebook(), indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"notebook": str(notebook), "bytes": notebook.stat().st_size,
                      "development_images": 20, "labels_embedded": False, "inference_performed": False}))


if __name__ == "__main__":
    main()
