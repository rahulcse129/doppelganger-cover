"""Build a self-contained Colab notebook from an explicit, secret-free file list."""

import base64
from io import BytesIO
import json
from pathlib import Path
import textwrap
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_FILES = [
    "requirements.txt", "requirements-colab.txt", "requirements-colab.lock.txt",
    "requirements-colab-py313.lock.txt", "configs/phase1.json",
    "prompts/invoice.v1.txt", "src/__init__.py", "src/schema.py", "src/phase1.py",
    "src/patram.py", "scripts/__init__.py", "scripts/prepare_smoke.py",
    "scripts/patram_preflight.py", "scripts/phase1_infer.py", "scripts/check_phase1.py",
]


def bundled_source() -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in RUNTIME_FILES:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, (ROOT / name).read_bytes())
    return buffer.getvalue()


def markdown(text):
    return {"cell_type": "markdown", "metadata": {},
            "source": textwrap.dedent(text).strip().splitlines(keepends=True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": textwrap.dedent(text).strip().splitlines(keepends=True)}


def build_notebook() -> dict:
    payload = base64.b64encode(bundled_source()).decode("ascii")
    cells = [markdown('''
        # Phase 1 — actual Patram GPU proof

        Open this notebook in Google Colab; select **Runtime → Change runtime type → GPU**.
        This notebook embeds this project's runtime source, so no public repository or
        second upload is needed. It contains no model output or Hugging Face token.

        1. Accept gated access at https://huggingface.co/bharatgenai/Patram1.5-7B.
        2. Add a read-only `HF_TOKEN` in Colab's Secrets panel and enable notebook access.
        3. Run sections 1–6. Inspect the pinned custom source before acknowledging review.
        4. Run three synthetic invoices and ten warmed profile calls, inspect the outputs.
        5. Follow the runtime restart instructions, replay checkpoints, and download evidence.

        Full precision is selected on a suitable 20 GiB+ GPU. `auto` selects experimental
        NF4 4-bit on smaller supported GPUs such as a T4. This does not claim that the
        custom model supports quantization until a real run succeeds. No paid resources
        are requested or purchased. Model compatibility remains unverified locally.

        Your playbook requires review of pinned custom code. That code is gated and
        could not be reviewed in the local build environment. The review step below is
        required before this notebook executes it. Keep the notebook private while testing.
    '''), code(f'''
        # 1. Restore the exact embedded project source (rerun after runtime restart).
        import base64, io, json, os, pathlib, subprocess, sys, uuid, zipfile
        if "NOTEBOOK_SESSION_ID" not in globals():
            NOTEBOOK_SESSION_ID = str(uuid.uuid4())
        PROJECT = pathlib.Path("/content/doppelganger-cover")
        PROJECT.mkdir(parents=True, exist_ok=True)
        BUNDLE = "{payload}"
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(BUNDLE))) as archive:
            for item in archive.infolist():
                target = (PROJECT / item.filename).resolve()
                if not target.is_relative_to(PROJECT.resolve()) or item.file_size > 2_000_000:
                    raise RuntimeError("Invalid embedded source path or size")
                target.parent.mkdir(parents=True, exist_ok=True)
                bundled = archive.read(item)
                if target.exists() and target.read_bytes() != bundled:
                    print("Preserving existing modified runtime file:", item.filename)
                    continue
                target.write_bytes(bundled)
        os.chdir(PROJECT)
        if str(PROJECT) not in sys.path:
            sys.path.insert(0, str(PROJECT))
        os.environ["HF_HOME"] = "/content/.cache/huggingface"
        print("Runtime source restored. Notebook session:", NOTEBOOK_SESSION_ID)
    '''), code('''
        # 2. Cheap hardware check before installing or downloading weights.
        import shutil
        smi = shutil.which("nvidia-smi")
        if not smi:
            raise RuntimeError("NO_GPU: select an NVIDIA GPU in Runtime > Change runtime type")
        subprocess.run([smi], check=True)
        print("Python:", sys.version.split()[0])
        if sys.version_info[:2] not in ((3, 12), (3, 13)):
            raise RuntimeError("Use a Python 3.12 or 3.13 runtime for the verified dependency locks")
        free_gib = shutil.disk_usage("/content").free / 1024**3
        print("Free disk GiB:", round(free_gib, 1))
        if free_gib < 22:
            raise RuntimeError("At least 22 GiB free is required for this setup")
    '''), code('''
        # 3. Install pinned Linux CUDA dependencies. Run once per fresh VM.
        # If Colab asks for a Python-session restart, restart, rerun section 1,
        # then continue at section 4 without reinstalling.
        lock = "requirements-colab-py313.lock.txt" if sys.version_info[:2] == (3, 13) else "requirements-colab.lock.txt"
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", lock])
    '''), code('''
        # 4. Secrets, persistent checkpoint location and inference settings.
        # Rerun this section after a runtime restart.
        from google.colab import userdata
        try:
            os.environ["HF_TOKEN"] = userdata.get("HF_TOKEN")
        except Exception:
            raise RuntimeError("Add HF_TOKEN to Colab Secrets and enable notebook access") from None
        if not os.environ.get("HF_TOKEN"):
            raise RuntimeError("HF_TOKEN secret is empty")
        PERSIST_TO_DRIVE = True  # False uses ephemeral storage; download before VM deletion.
        if PERSIST_TO_DRIVE:
            from google.colab import drive
            drive.mount("/content/drive")
            RUN_DIR = pathlib.Path("/content/drive/MyDrive/DoppelgangerCOVER/phase1-colab")
        else:
            RUN_DIR = PROJECT / "results/phase1-colab"
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_DIR = pathlib.Path("/content/.cache/huggingface")
        from src.phase1 import InferenceConfig, load_inference_config, preflight, write_json
        PRECISION = "auto"  # bf16, fp16 or experimental 4bit can also be explicit.
        settings = load_inference_config(PROJECT / "configs/phase1.json").model_dump()
        settings["precision"] = PRECISION
        CONFIG = InferenceConfig.model_validate(settings)
        CONFIG_PATH = PROJECT / "configs/session.phase1.json"
        write_json(CONFIG_PATH, CONFIG.model_dump())
        report = preflight(CACHE_DIR)
        write_json(RUN_DIR / "environment_preflight.json", report)
        print(json.dumps(report, indent=2))  # Presence flag only, never the token.
        if report["blockers"]:
            raise RuntimeError("Resolve the preflight blockers before proceeding")
    '''), code('''
        # 5. Download source/config only at the fixed model commit. No weights yet.
        from src.phase1 import prepare_source_review
        SNAPSHOT = prepare_source_review(CONFIG, RUN_DIR, CACHE_DIR)
        manifest = json.loads((RUN_DIR / "source_manifest.json").read_text())
        print("Pinned revision:", CONFIG.revision)
        print("Source snapshot:", SNAPSHOT)
        print(chr(10).join(manifest["files"]))
    '''), code('''
        # Inspect the official inference recipe and custom processor.
        # All other custom .py files listed above also require review.
        from IPython.display import Code, display
        for relative in ("examples/inference_hf.py", "examples/hf_examples.py", "processing_patram15.py"):
            source = SNAPSHOT / relative
            if source.exists():
                print("SOURCE:", relative)
                display(Code(source.read_text(), language="python"))
        # Compare the official image preparation/generation call to src/patram.py.
        # If the standard Transformers multimodal call differs, stop and return
        # the pinned source files for adapter correction before running weights.
    '''), code('''
        # 6. Acknowledge completed source and API review, as required by the plan.
        SOURCE_CODE_AND_RECIPE_REVIEWED = False  # Change only after actual inspection.
        if not SOURCE_CODE_AND_RECIPE_REVIEWED:
            raise RuntimeError("Review the pinned code and verify the adapter recipe first")
        from src.phase1 import acknowledge_source_review
        acknowledge_source_review(CONFIG, RUN_DIR, SNAPSHOT)
        print("Pinned source review receipt saved.")
    '''), code('''
        # 7. Render three fixed setup images. Rerun after restart if needed.
        # Labels remain evaluation-only and are never passed to PatramReader.
        from scripts.prepare_smoke import prepare_smoke
        from IPython.display import Image as DisplayImage, display
        IMAGES_DIR = PROJECT / "data/generated/phase1-smoke"
        images = prepare_smoke(IMAGES_DIR)
        for image in images:
            display(DisplayImage(filename=str(image), width=620))
    '''), code('''
        # 8. Run actual inference. Partial records checkpoint after every call.
        # Reuse the same run folder only with unchanged source/config/images/runtime.
        # One warm-up + three smoke + ten profile calls: 14 actual reads initially.
        if not (RUN_DIR / "notebook_run_session.json").exists():
            write_json(RUN_DIR / "notebook_run_session.json", {
                "notebook_session_id": NOTEBOOK_SESSION_ID,
            })
        command = [sys.executable, "-m", "scripts.phase1_infer",
                   "--config", str(CONFIG_PATH), "--images-dir", str(IMAGES_DIR),
                   "--run-dir", str(RUN_DIR), "--cache-dir", str(CACHE_DIR)]
        # Process-level bound includes download/load overhead. Individual generation
        # max_time is a soft decoding bound; this outer timeout kills the worker.
        completed = subprocess.run(command, timeout=5400)
        if completed.returncode:
            raise RuntimeError("Inference did not complete; inspect saved raw/error records")
        profile = json.loads((RUN_DIR / "gpu_profile.json").read_text())
        print(json.dumps(profile, indent=2))
    '''), code('''
        # 9. Inspect actual raw/normalized outputs beside the three source images.
        smoke_records = []
        for path in sorted((RUN_DIR / "records").glob("*.json")):
            record = json.loads(path.read_text())["payload"]
            if record["slot"].startswith("smoke/"):
                smoke_records.append(record)
        smoke_records.sort(key=lambda r: r["slot"])
        for record in smoke_records:
            print(record["slot"], "RAW:", record["raw_output"])
            print("NORMALIZED:", json.dumps(record["normalized"], indent=2))
        print("Compare all fields against section 7, especially the absent fields on SETUP-003.")
    '''), code('''
        # 10. Record actual human inspection; do not infer it from successful JSON.
        MANUAL_OUTPUTS_REVIEWED = False  # Change after checking all three pages.
        REVIEW_NOTES = ""  # State any discrepancies; keep private data out.
        if not MANUAL_OUTPUTS_REVIEWED or len(smoke_records) != 3:
            raise RuntimeError("Inspect the three actual source/output pairs first")
        write_json(RUN_DIR / "manual_review.json", {
            "reviewed": True, "source_record_ids": [r["record_id"] for r in smoke_records],
            "notes": REVIEW_NOTES,
        })
    '''), markdown('''
        ## 11. Restart and resume

        After saving checkpoints and manual review, choose **Runtime → Restart session**.
        Then rerun sections **1, 4 and 7**, using the same run directory and precision.
        Do not rerun installation or inference. Run the following cell to verify every
        genuine checkpoint in a fresh process without loading weights or issuing calls.
        A changed notebook-session ID is also required; rerunning this cell in the
        original kernel cannot count as restart evidence. A deleted VM needs installation
        again; Drive checkpoints survive, but local model cache does not.
    '''), code('''
        # 11. Zero-call replay after restart, then check the Phase 1 evidence gate.
        original = json.loads((RUN_DIR / "notebook_run_session.json").read_text())
        if original["notebook_session_id"] == NOTEBOOK_SESSION_ID:
            raise RuntimeError("Restart the notebook session and rerun sections 1, 4 and 7 first")
        command = [sys.executable, "-m", "scripts.phase1_infer", "--replay-only",
                   "--config", str(CONFIG_PATH), "--images-dir", str(IMAGES_DIR),
                   "--run-dir", str(RUN_DIR), "--cache-dir", str(CACHE_DIR)]
        subprocess.run(command, check=True, timeout=120)
        write_json(RUN_DIR / "restart_check.json", {
            "original_notebook_session_id": original["notebook_session_id"],
            "restarted_notebook_session_id": NOTEBOOK_SESSION_ID,
        })
        subprocess.run([sys.executable, "-m", "scripts.check_phase1", "--run-dir", str(RUN_DIR)],
                       check=True, timeout=120)
    '''), code('''
        # 12. Download evidence (also useful after a failed/incomplete run).
        # No environment dump, token, model weights or HF cache is included.
        import shutil
        from google.colab import files
        export_root = PROJECT / "results/phase1-export"
        export_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(RUN_DIR, export_root / "run", dirs_exist_ok=True)
        shutil.copytree(IMAGES_DIR, export_root / "smoke-images", dirs_exist_ok=True)
        archive = shutil.make_archive(str(PROJECT / "phase1-evidence"), "zip", export_root)
        files.download(archive)
    '''), markdown('''
        A passed G1 proves this limited inference/profile/restart exercise, not held-out
        accuracy or the COVER algorithm. Return the evidence archive to the project for
        review before updating the evaluation config with measured precision/revision.

        References: [Patram model card](https://huggingface.co/bharatgenai/Patram1.5-7B),
        [Colab resource limits](https://research.google.com/colaboratory/faq.html#resource-limits).
        Actual hardware and session availability vary; the notebook makes no promise
        that a free runtime or experimental quantization will work.
    ''')]
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {
        "colab": {"name": "phase1_colab.ipynb", "provenance": [], "toc_visible": True},
        "accelerator": "GPU", "kernelspec": {"name": "python3", "display_name": "Python 3"},
        "language_info": {"name": "python"},
    }, "cells": [{**cell, "id": f"phase1-{index:02}"} for index, cell in enumerate(cells)]}


def main() -> None:
    path = ROOT / "notebooks/phase1_colab.ipynb"
    path.write_text(json.dumps(build_notebook(), indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"notebook": str(path), "embedded_files": len(RUNTIME_FILES),
                      "model_outputs_included": False}))


if __name__ == "__main__":
    main()
