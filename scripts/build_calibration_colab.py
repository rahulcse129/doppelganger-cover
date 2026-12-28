"""Build a calibration-only Colab bundle; keep truth values and held-out pages local."""

import ast
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import zipfile

from PIL import Image, ImageDraw, ImageFont

from scripts.build_cover_colab import RUNTIME_FILES as PHASE5_FILES
from scripts.build_colab import code, markdown
from scripts.calibration_run import PHASE6_FILES
from src.evidence import ArithmeticRelation, EvidenceContext, FieldEvidence
from src.phase1 import canonical, digest, write_json
from src.schema import FieldId, Region


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "data/phase6-calibration/"
RUNTIME_FILES = tuple(dict.fromkeys((*PHASE5_FILES, *PHASE6_FILES,
                                    "configs/phase6.json", "configs/phase6.costs.json",
                                    "configs/calibration.manifest.json", "configs/morphbench-india-v1.freeze.json")))


def calibration_context(annotation):
    if annotation["split"] != "calibration":
        raise ValueError("This adapter accepts only calibration metadata")
    def region(box):
        return Region(x0=box[0], y0=box[1], x1=box[2], y1=box[3], source="synthetic_diagnostic")
    return EvidenceContext(
        original_sha256=annotation["sha256"], image_size=tuple(annotation["image_size"]), mode="metadata_assisted_diagnostic",
        fields={FieldId(name): FieldEvidence(regions=[region(box) for box in annotation["regions"][name]],
                answerability=annotation["answerability"][name], validated=True, complete=True,
                validation_note="Complete renderer region inventory; calibration diagnostic metadata only") for name in annotation["regions"]},
        protected_regions=[region(box) for box in annotation["label_regions"].values()] + [region(item["box"]) for item in annotation["distractors"]],
        equations=[ArithmeticRelation.model_validate(item) for item in annotation["relations"]],
        dependency_graph_complete=True, dependency_note="Declared one-item arithmetic; all direct duplicate occurrences enumerated",
        edit_surface_verified=annotation["capture"] == "clean_render",
        surface_note="Known renderer white surface; scan surfaces are intentionally ineligible")


def practice_image():
    """A new source outside every frozen split; no runtime boxes are exported."""
    image = Image.new("RGB", (1200, 1560), "white")
    draw = ImageDraw.Draw(image)
    title = ImageFont.load_default(size=46)
    font = ImageFont.load_default(size=30)
    draw.text((65, 65), "PRACTICE INVOICE - FICTIONAL", font=title, fill="black")
    values = [("Invoice Number", "PRACTICE-0628"), ("Invoice Date", "2026-12-28"),
              ("Supplier", "Cedar Practice Supplies"), ("Quantity", "3"), ("Unit Rate", "INR 120.00"),
              ("Subtotal", "INR 360.00"), ("Tax Rate", "5%"), ("Tax Amount", "INR 18.00"), ("Total", "INR 378.00")]
    for index, (name, value) in enumerate(values):
        y = 190 + index*125
        draw.text((70, y), name + ":", font=font, fill="black")
        draw.text((420, y), value, font=font, fill="black")
        draw.line((70, y+60, 1120, y+60), fill="#c5c5c5", width=1)
    draw.text((70, 1400), "Synthetic practice only; INR, one item, no other charges.", font=ImageFont.load_default(size=23), fill="black")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), image.size


def prepare_costs():
    path = ROOT / "configs/phase6.costs.json"
    if path.exists():
        return
    from scripts.review_cover_pilot import review
    evidence = ROOT / "results/phase5-colab-import/dfb8ac4944320973"
    report = review(evidence)
    estimate = math.ceil(report["max_followup_seconds"] * 1.05 / 5) * 5
    write_json(path, {"source": "independently_reviewed_phase5_development_only",
                      "archive_sha256": "dfb8ac494432097384bf2a96515501a2884042d4487e62d8fd5bbd38c43da7da",
                      "reads": report["followup_records"], "active_documents": 4,
                      "median_seconds": report["median_followup_seconds"], "min_seconds": report["min_followup_seconds"],
                      "max_seconds": report["max_followup_seconds"], "estimated_test_seconds": estimate,
                      "estimate_rule": "ceil(max observed development follow-up * 1.05 / 5) * 5",
                      "valid_candidates": 11, "ineligible_candidates": 4, "invalid_candidates": 0,
                      "eligible_utility": 1, "inapplicable_utility": 0, "utility_is_not_correctness_probability": True,
                      "limitation": "Eight selected reads across four active pages/two development families; unselected and new layouts unmeasured"})


def stored_assets():
    path = ROOT / "notebooks/phase6_colab.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    tree = ast.parse("".join(notebook["cells"][1]["source"]))
    encoded = next(node.value.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                   and isinstance(node.value, ast.Constant)
                   and any(isinstance(t, ast.Name) and t.id == "BUNDLE" for t in node.targets))
    with zipfile.ZipFile(BytesIO(base64.b64decode(encoded))) as archive:
        return {name: archive.read(name) for name in archive.namelist() if name.startswith(PREFIX)}


def prepare_assets():
    prepare_costs()
    manifest_path = ROOT / "configs/calibration.manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        names = [PREFIX + row[kind+"_path"] for row in manifest["documents"] + [manifest["practice"]] for kind in ("image", "evidence")]
        if all((ROOT/name).exists() for name in names):
            return {name: (ROOT/name).read_bytes() for name in names}
        return stored_assets()
    dataset = ROOT / "data/generated/morphbench-india-v1"
    labels = dataset / "evaluation/calibration/truth.jsonl"
    frozen = json.loads((ROOT / "configs/morphbench-india-v1.freeze.json").read_text())
    if digest(labels.read_bytes()) != frozen["files"]["evaluation/calibration/truth.jsonl"]:
        raise ValueError("Calibration annotations changed")
    annotations = [json.loads(line) for line in labels.read_text().splitlines()]
    assets, documents = {}, []
    for annotation in annotations:
        context = calibration_context(annotation)
        image = (dataset / annotation["image_path"]).read_bytes()
        if digest(image) != context.original_sha256:
            raise ValueError("Calibration source image changed")
        name = annotation["document_id"]
        row = {"document_id": name, "split": "calibration", "template_family": annotation["template_family"],
               "dataset_image_path": annotation["image_path"]}
        for kind, relative, data in (("image", "images/"+name+".png", image),
                                     ("evidence", "evidence/"+name+".json", canonical(context.model_dump(mode="json")))):
            assets[PREFIX+relative] = data
            row[kind+"_path"], row[kind+"_sha256"] = relative, digest(data)
        documents.append(row)
    image, size = practice_image()
    sha = digest(image)
    context = EvidenceContext(original_sha256=sha, image_size=size, mode="runtime",
                              fields={field: FieldEvidence(regions=[]) for field in FieldId})
    practice = {"document_id": "practice-runtime-"+sha[:16], "split": "practice"}
    for kind, relative, data in (("image", "practice/source.png", image),
                                 ("evidence", "practice/evidence.json", canonical(context.model_dump(mode="json")))):
        assets[PREFIX+relative] = data
        practice[kind+"_path"], practice[kind+"_sha256"] = relative, digest(data)
    write_json(manifest_path, {"scope": "metadata_assisted_synthetic_calibration", "count": 30,
                              "dataset_sha256": frozen["dataset_sha256"],
                              "calibration_labels_sha256": digest(labels.read_bytes()),
                              "documents": documents, "practice": practice})
    return assets


def bundle_source():
    assets = prepare_assets()
    manifest = json.loads((ROOT / "configs/calibration.manifest.json").read_text())
    for row in manifest["documents"]+[manifest["practice"]]:
        for kind in ("image", "evidence"):
            if digest(assets[PREFIX+row[kind+"_path"]]) != row[kind+"_sha256"]:
                raise ValueError("Frozen calibration asset changed")
    sources = {name: (ROOT/name).read_bytes() for name in RUNTIME_FILES}
    sources.update(assets)
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(sources.items()):
            info = zipfile.ZipInfo(name, date_time=(2026,12,28,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return output.getvalue()


def restore_local_assets():
    for name, data in prepare_assets().items():
        path = ROOT/name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_bytes() != data:
            raise ValueError("Refusing to overwrite changed calibration assets")
        if not path.exists():
            path.write_bytes(data)


def build_notebook():
    payload = base64.b64encode(bundle_source()).decode("ascii")
    cells = [markdown('''
        # Phase 6 — calibration collection and live practice

        **Calibration only: 30 pages from three isolated calibration families.**
        Evidence boxes and answerability are explicitly metadata-assisted. No truth
        values or held-out pages are embedded. Threshold/budget selection happens
        locally after independent review, never by guessing from successful JSON.

        The run performs 30 new original reads, up to two selected follow-ups each,
        one new practice-page read and one separate warm-up on the initial load.
        Expect about 80 reads after eligibility skips, at most 92 initially. At
        development timings allow roughly an hour plus loading; actual costs vary.
        Each new model load adds a disclosed warm-up. No paid compute is purchased.

        Use Python 3.12/3.13, T4 GPU and existing HF_TOKEN Secrets. Run the seven
        numbered cells individually. A dedicated Drive folder preserves prior runs.
        The separate practice page is outside all frozen splits and supplies no
        localization: it must route safely to review/abstain, with zero test reads.
        This does not establish automatic runtime localization or reliable release.
    '''), code(f'''
        # 1. Restore exact runtime source, calibration images/diagnostic contexts and practice image.
        import base64, io, json, os, pathlib, subprocess, sys, zipfile
        PROJECT = pathlib.Path("/content/doppelganger-cover-phase6")
        PROJECT.mkdir(parents=True, exist_ok=True)
        BUNDLE = "{payload}"
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(BUNDLE))) as archive:
            for entry in archive.infolist():
                target = (PROJECT / entry.filename).resolve()
                if not target.is_relative_to(PROJECT.resolve()) or entry.file_size > 2_000_000:
                    raise RuntimeError("Unsafe embedded path/size")
                data = archive.read(entry)
                if target.exists() and target.read_bytes() != data:
                    raise RuntimeError("Existing source differs; preserve it and use a new project directory")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    target.write_bytes(data)
        os.chdir(PROJECT)
        if str(PROJECT) not in sys.path:
            sys.path.insert(0, str(PROJECT))
        os.environ["HF_HOME"] = "/content/.cache/huggingface"
        print("Thirty calibration pages and one distinct practice page restored. No truth values/held-out pages.")
    '''), code('''
        # 2. Reuse pinned dependencies, installing only missing/different versions.
        import importlib.metadata as metadata
        import shutil
        if sys.version_info[:2] not in ((3,12),(3,13)) or not shutil.which("nvidia-smi"):
            raise RuntimeError("Select a Python 3.12/3.13 NVIDIA GPU runtime")
        subprocess.run(["nvidia-smi"], check=True)
        lock = "requirements-colab-py313.lock.txt" if sys.version_info[:2] == (3,13) else "requirements-colab.lock.txt"
        missing = []
        for line in pathlib.Path(lock).read_text().splitlines():
            if "==" not in line or line.lstrip().startswith("#"):
                continue
            name, expected = line.strip().split("==",1)
            try:
                actual = metadata.version(name).split("+")[0]
            except metadata.PackageNotFoundError:
                actual = None
            if actual != expected:
                missing.append(name)
        if missing:
            print("Installing pinned dependencies:", missing)
            subprocess.check_call([sys.executable,"-m","pip","install","-r",lock])
            print("If Colab requests a restart, restart then rerun cells 1–3.")
        else:
            print("Pinned dependencies already installed.")
    '''), code('''
        # 3. CPU-only plan and exact source/index/evidence validation, no model.
        subprocess.run([sys.executable,"-m","scripts.calibration_run","--mode","plan",
                        "--run-dir",str(PROJECT / "results/plan")], check=True, timeout=180)
    '''), code('''
        # 4. Reuse secret, independent Drive folder, preflight and prior source review.
        from google.colab import userdata, drive
        try:
            os.environ["HF_TOKEN"] = userdata.get("HF_TOKEN")
        except Exception:
            raise RuntimeError("Enable this notebook's access to HF_TOKEN in Colab Secrets") from None
        if not os.environ.get("HF_TOKEN"):
            raise RuntimeError("HF_TOKEN is empty")
        drive.mount("/content/drive")
        RUN_DIR = pathlib.Path("/content/drive/MyDrive/DoppelgangerCOVER/phase6-calibration-v1")
        CACHE_DIR = pathlib.Path("/content/.cache/huggingface")
        from src.phase1 import load_inference_config, preflight
        from src.baseline import prepare_reviewed_model
        setup = preflight(CACHE_DIR)
        print(json.dumps(setup,indent=2))  # Token presence only.
        if setup["blockers"]:
            raise RuntimeError("Resolve setup blockers before starting calibration")
        prepare_reviewed_model(load_inference_config(PROJECT / "configs/phase3.json"),RUN_DIR,CACHE_DIR,
                               PROJECT / "configs/patram.source-review.json")
    '''), code('''
        # 5. Actual calibration and new live practice input; checkpoint immediately.
        # A first run can take about an hour. Keep checkpoints if disconnected.
        command = [sys.executable,"-m","scripts.calibration_run","--mode","live",
                   "--run-dir",str(RUN_DIR),"--cache-dir",str(CACHE_DIR)]
        completed = subprocess.run(command,timeout=10800)
        if completed.returncode:
            error = RUN_DIR / "last_error.json"
            print(error.read_text() if error.exists() else "Incomplete run; preserve/export evidence")
            raise RuntimeError("Incomplete calibration; export evidence. Do not delete journals or records.")
        print((RUN_DIR / "calibration_summary.json").read_text())
        practice = json.loads((RUN_DIR / "practice/result.json").read_text())
        print("PRACTICE:", practice["stop_reason"], {k:v["status"] for k,v in practice["fields"].items()})
    '''), code('''
        # 6. Independent-process zero-call replay. No model loading or new generation.
        completed = subprocess.run([sys.executable,"-m","scripts.calibration_run","--mode","replay",
                                    "--run-dir",str(RUN_DIR),"--cache-dir",str(CACHE_DIR)],timeout=600)
        if completed.returncode:
            error = RUN_DIR / "last_error.json"
            print(error.read_text() if error.exists() else "Replay incomplete")
            raise RuntimeError("Preserve/export replay error")
        replay = json.loads((RUN_DIR / "replay_summary.json").read_text())
        assert replay["new_calls_this_process"] == replay["new_warmup_calls"] == 0
        assert not replay["model_loaded_this_process"]
        print(json.dumps(replay,indent=2))
    '''), code('''
        # 7. Export complete or partial evidence; includes exact source and fixed inputs.
        from google.colab import files
        output = PROJECT / "phase6-calibration-evidence.zip"
        with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as archive:
            for path in RUN_DIR.rglob("*"):
                if path.is_file():
                    archive.write(path,"run/" + path.relative_to(RUN_DIR).as_posix())
            for folder in ("src","scripts","configs","prompts","data/phase6-calibration"):
                for path in (PROJECT / folder).rglob("*"):
                    if path.is_file() and "__pycache__" not in path.parts:
                        archive.write(path,"source/" + path.relative_to(PROJECT).as_posix())
        files.download(str(output))
    '''), markdown('''
        Return **phase6-calibration-evidence.zip** for independent source/response,
        replay and practice review. Only then will calibration-only labels select
        the operating point and a source-commit-bound freeze be issued. G6 remains
        pending; do not run held-out pages or choose a threshold manually.
    ''')]
    return {"nbformat":4,"nbformat_minor":5,"metadata":{
        "colab":{"name":"phase6_colab.ipynb","provenance":[]},"accelerator":"GPU",
        "kernelspec":{"name":"python3","display_name":"Python 3"},"language_info":{"name":"python"}},
        "cells":[{**cell,"id":f"phase6-{i:02}"} for i,cell in enumerate(cells)]}


def main():
    restore_local_assets()
    target = ROOT / "notebooks/phase6_colab.ipynb"
    target.write_text(json.dumps(build_notebook(),indent=1)+"\n",encoding="utf-8")
    print(json.dumps({"notebook":str(target),"bytes":target.stat().st_size,"calibration_pages":30,
                      "practice_pages":1,"truth_values_embedded":False,"held_out_pages":0,"model_calls":0}))


if __name__ == "__main__":
    main()
