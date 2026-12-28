"""Package the fixed metadata-assisted development pilot with actual prior baselines."""

import ast
import base64
from io import BytesIO
import json
from pathlib import Path
import zipfile

from scripts.build_baseline_colab import RUNTIME_FILES as BASELINE_FILES
from scripts.build_colab import code, markdown
from scripts.cover_pilot import ENGINE_FILES
from src.phase1 import canonical, digest, write_json


ROOT = Path(__file__).resolve().parents[1]
ASSET_PREFIX = "data/phase5-pilot/"
RUNTIME_FILES = tuple(dict.fromkeys((*BASELINE_FILES, *ENGINE_FILES, "configs/phase5-pilot.json",
                                    "configs/phase5-pilot.manifest.json")))


def stored_assets():
    notebook = ROOT / "notebooks/phase5_colab.ipynb"
    if not notebook.exists():
        raise ValueError("Restore development sources/evidence or the tracked Phase 5 notebook")
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    tree = ast.parse("".join(cells[1]["source"]))
    encoded = next(node.value.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                   and isinstance(node.value, ast.Constant)
                   and any(isinstance(target, ast.Name) and target.id == "BUNDLE" for target in node.targets))
    with zipfile.ZipFile(BytesIO(base64.b64decode(encoded))) as archive:
        return {name: archive.read(name) for name in archive.namelist() if name.startswith(ASSET_PREFIX)}


def prepare_assets():
    manifest_path = ROOT / "configs/phase5-pilot.manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        names = [ASSET_PREFIX + row[kind + "_path"] for row in manifest["documents"]
                 for kind in ("image", "baseline", "evidence")]
        if all((ROOT / name).exists() for name in names):
            return {name: (ROOT / name).read_bytes() for name in names}
        return stored_assets()
    # Only this one-time preparation reads development annotation metadata.
    # Truth values are excluded from the resulting evidence context and bundle.
    from scripts.operator_diagnostics import synthetic_context
    dataset = ROOT / "data/generated/morphbench-india-v1"
    annotations = [json.loads(line) for line in (dataset / "evaluation/development/truth.jsonl").read_text().splitlines()]
    baselines_path = ROOT / "results/phase3-colab-import/999c6b59989e500b/run/dev_baseline.jsonl"
    baselines = {record["document_id"]: record for record in map(json.loads, baselines_path.read_text().splitlines())}
    families = sorted({row["template_family"] for row in annotations})
    choices = [("complete", 0), ("repeated_total", 1), ("absent_supplier", 0), ("ambiguous_date", 1), ("mild_scan", 0)]
    assets, documents = {}, []
    for profile, family_index in choices:
        row = next(item for item in annotations if item["profile"] == profile and item["template_family"] == families[family_index])
        record = baselines[row["document_id"]]
        context = synthetic_context(row)
        image = (dataset / row["image_path"]).read_bytes()
        if digest(image) != row["sha256"] or record["original_sha256"] != row["sha256"] or record["origin"] != "live_patram":
            raise ValueError("Prior development sources/provenance changed")
        name = row["document_id"]
        contents = {"image": ("images/" + name + ".png", image),
                    "baseline": ("baseline/" + name + ".json", canonical(record)),
                    "evidence": ("evidence/" + name + ".json", canonical(context.model_dump(mode="json")))}
        document = {"document_id": name, "split": "development", "template_family": row["template_family"],
                    "profile": profile, "original_sha256": row["sha256"], "baseline_record_id": record["record_id"]}
        for kind, (relative, data) in contents.items():
            assets[ASSET_PREFIX + relative] = data
            document[kind + "_path"], document[kind + "_sha256"] = relative, digest(data)
        documents.append(document)
    development = json.loads((ROOT / "configs/development.manifest.json").read_text())
    write_json(manifest_path, {"scope": "metadata_assisted_development_pilot", "count": 5,
                              "dataset_sha256": development["dataset_sha256"],
                              "baseline_archive_sha256": "999c6b59989e500bbff7e31ba5e200541a24ba7b5fef594cd9b0b3175be30c12",
                              "documents": documents})
    return assets


def bundle_source():
    assets = prepare_assets()
    spec = json.loads((ROOT / "configs/phase5-pilot.manifest.json").read_text(encoding="utf-8"))
    for row in spec["documents"]:
        for kind in ("image", "baseline", "evidence"):
            if digest(assets[ASSET_PREFIX + row[kind + "_path"]]) != row[kind + "_sha256"]:
                raise ValueError("Frozen pilot asset changed")
    sources = {name: (ROOT / name).read_bytes() for name in RUNTIME_FILES}
    sources.update(assets)
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(sources.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


def restore_local_assets():
    for name, data in prepare_assets().items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_bytes() != data:
            raise ValueError("Refusing to overwrite changed pilot assets")
        if not path.exists():
            path.write_bytes(data)


def build_notebook():
    payload = base64.b64encode(bundle_source()).decode("ascii")
    cells = [markdown('''
        # Phase 5 — COVER development pilot

        **Metadata-assisted diagnostic, not an unseen-upload runtime result.**
        Five frozen development pages from both development families cover a
        complete invoice, repeated total, absent supplier, ambiguous date and scan.
        Generator-derived evidence regions/answerability are explicitly included;
        no truth values, calibration pages or held-out pages are included.

        The five original predictions are actual verified Phase 3 records, reused
        without new baseline reads. COVER selects at most **two follow-up images
        per invoice**, with provisional **50s estimates / 100s budget**. The scan
        is ineligible. Expect at most **eight new follow-up reads + one warm-up**
        on the first successful load, roughly six minutes plus model loading if
        calls resemble the original 40s median. Actual transformed cost is unknown.
        In-flight calls can exceed estimates; further calls stop after an overrun.

        Use Python 3.12/3.13 with T4 GPU and your existing HF_TOKEN secret. Run
        cells individually in order. A dedicated project and Drive folder preserve
        prior runs. No compute is purchased. With no calibrated policy, original
        non-null values remain **review**, nulls **abstain**, even if tests agree.
        G5 requires actual outputs, zero-call replay and independent review.
    '''), code(f'''
        # 1. Restore exact source, five originals, prior actual baselines and diagnostic evidence.
        import base64, io, json, os, pathlib, subprocess, sys, zipfile
        PROJECT = pathlib.Path("/content/doppelganger-cover-phase5")
        PROJECT.mkdir(parents=True, exist_ok=True)
        BUNDLE = "{payload}"
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(BUNDLE))) as archive:
            for entry in archive.infolist():
                target = (PROJECT / entry.filename).resolve()
                if not target.is_relative_to(PROJECT.resolve()) or entry.file_size > 2_000_000:
                    raise RuntimeError("Unsafe embedded path or size")
                data = archive.read(entry)
                if target.exists() and target.read_bytes() != data:
                    raise RuntimeError("Existing project differs; preserve it and use a new PROJECT path")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    target.write_bytes(data)
        os.chdir(PROJECT)
        if str(PROJECT) not in sys.path:
            sys.path.insert(0, str(PROJECT))
        os.environ["HF_HOME"] = "/content/.cache/huggingface"
        print("Five development sources restored. Diagnostic boxes are explicitly labelled.")
    '''), code('''
        # 2. Check T4 and reuse/install the pinned Python 3.12 or 3.13 dependencies.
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
            print("If Colab requests a restart, restart and rerun cells 1–3.")
        else:
            print("Pinned dependencies already installed.")
    '''), code('''
        # 3. CPU-only preflight: verify fixed assets and construct candidates without a model.
        # This disposable local plan is separate from the persistent Drive pilot run.
        command = [sys.executable, "-m", "scripts.cover_pilot", "--mode", "plan",
                   "--run-dir", str(PROJECT / "results/plan")]
        subprocess.run(command, check=True, timeout=120)
        from scripts.cover_pilot import load_pilot
        manifest, pilot_inputs = load_pilot(PROJECT / "configs/phase5-pilot.manifest.json", PROJECT / "data/phase5-pilot")
        print([(row["profile"], row["document_id"]) for row, *_ in pilot_inputs])
        print("Plan only: no inference, no model relation evidence.")
    '''), code('''
        # 4. Reuse HF_TOKEN and mount a new independent Drive run folder.
        from google.colab import userdata, drive
        try:
            os.environ["HF_TOKEN"] = userdata.get("HF_TOKEN")
        except Exception:
            raise RuntimeError("Enable this notebook's HF_TOKEN access in Colab Secrets") from None
        if not os.environ.get("HF_TOKEN"):
            raise RuntimeError("HF_TOKEN is empty")
        drive.mount("/content/drive")
        RUN_DIR = pathlib.Path("/content/drive/MyDrive/DoppelgangerCOVER/phase5-dev-pilot-v1")
        CACHE_DIR = pathlib.Path("/content/.cache/huggingface")
        from src.phase1 import load_inference_config, preflight
        from src.baseline import prepare_reviewed_model
        setup = preflight(CACHE_DIR)
        print(json.dumps(setup, indent=2))  # Prints token presence, never token value.
        if setup["blockers"]:
            raise RuntimeError("Resolve setup blockers before inference")
        prepare_reviewed_model(load_inference_config(PROJECT / "configs/phase3.json"), RUN_DIR,
                               CACHE_DIR, PROJECT / "configs/patram.source-review.json")
        print("Pinned source matches prior review; no additional model-code approval required.")
    '''), code('''
        # 5. Real selected-image inference: one shared schema response serves every relation.
        command = [sys.executable, "-m", "scripts.cover_pilot", "--mode", "live",
                   "--run-dir", str(RUN_DIR), "--cache-dir", str(CACHE_DIR)]
        completed = subprocess.run(command, timeout=3600)
        if completed.returncode:
            error = RUN_DIR / "last_error.json"
            print(error.read_text() if error.exists() else "Pilot incomplete; preserve all records")
            raise RuntimeError("Pilot incomplete; download evidence and share the error. Do not delete the journal.")
        print((RUN_DIR / "pilot_summary.json").read_text())
        print("All outputs are diagnostic development results. No calibrated acceptance or accuracy gain is claimed.")
    '''), code('''
        # 6. Zero-call replay in a fresh worker. Re-select before consulting saved outputs.
        command = [sys.executable, "-m", "scripts.cover_pilot", "--mode", "replay",
                   "--run-dir", str(RUN_DIR), "--cache-dir", str(CACHE_DIR)]
        completed = subprocess.run(command, timeout=180)
        if completed.returncode:
            error = RUN_DIR / "last_error.json"
            print(error.read_text() if error.exists() else "Replay failed")
            raise RuntimeError("Replay failed; preserve and export evidence")
        replay = json.loads((RUN_DIR / "replay_summary.json").read_text())
        assert replay["new_followup_calls"] == replay["new_warmup_calls"] == 0
        assert not replay["model_loaded_this_process"]
        print(json.dumps(replay, indent=2))
    '''), code('''
        # 7. Inspect originals, actual selected test copies and relation outcomes.
        from IPython.display import display
        from PIL import Image
        for path in sorted((RUN_DIR / "documents").glob("*.json")):
            result = json.loads(path.read_text())
            print("DOCUMENT", result["document_id"], "STOP", result["stop_reason"])
            source = next(image for row, image, *_ in pilot_inputs if row["document_id"] == result["document_id"])
            with Image.open(source) as image:
                display(image.copy().resize((500, 700)))
            for test in result["tests"]:
                candidate = RUN_DIR / "copies" / result["document_id"] / (test["test_ids"][0] + ".png")
                print("TEST COPY", test["test_ids"], "ACTUAL RECORD", test["inference_record_id"])
                with Image.open(candidate) as image:
                    display(image.copy().resize((500, 700)))
                print(json.dumps(test["evaluations"], indent=2))
            print({name: field["status"] for name, field in result["fields"].items()})
        print("Inspection is not inferred from successful JSON. Share observed discrepancies with the evidence ZIP.")
    '''), code('''
        # 8. Export full/partial evidence, including exact source and fixed pilot assets.
        from google.colab import files
        output = PROJECT / "phase5-development-evidence.zip"
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in RUN_DIR.rglob("*"):
                if path.is_file():
                    archive.write(path, "run/" + path.relative_to(RUN_DIR).as_posix())
            for folder in ("src", "scripts", "configs", "prompts", "data/phase5-pilot"):
                for path in (PROJECT / folder).rglob("*"):
                    if path.is_file() and "__pycache__" not in path.parts:
                        archive.write(path, "source/" + path.relative_to(PROJECT).as_posix())
        files.download(str(output))
    '''), markdown('''
        Upload **phase5-development-evidence.zip** for independent source, cost,
        selection, response and replay review. G5 remains pending until genuine
        artifacts are reviewed. Do not change final evaluation budgets or choose
        a release threshold from these five development pages.
    ''')]
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {
        "colab": {"name": "phase5_colab.ipynb", "provenance": []}, "accelerator": "GPU",
        "kernelspec": {"name": "python3", "display_name": "Python 3"}, "language_info": {"name": "python"}},
        "cells": [{**cell, "id": f"phase5-{i:02}"} for i, cell in enumerate(cells)]}


def main():
    restore_local_assets()
    notebook = ROOT / "notebooks/phase5_colab.ipynb"
    notebook.write_text(json.dumps(build_notebook(), indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"notebook": str(notebook), "bytes": notebook.stat().st_size,
                      "pilot_pages": 5, "new_model_calls": 0, "metadata_assisted": True}))


if __name__ == "__main__":
    main()
