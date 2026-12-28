"""Package the fifty frozen held-out images and diagnostic metadata, never truth values."""

import ast
import base64
from io import BytesIO
import json
from pathlib import Path
import zipfile

from scripts.build_colab import code, markdown
from scripts.final_eval import FINAL_FILES
from src.evidence import EvidenceContext, FieldEvidence, ArithmeticRelation
from src.phase1 import canonical, digest, write_json
from src.schema import FieldId, Region


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "data/phase7-heldout/"
SUPPLEMENT_FILES = (*FINAL_FILES,"scripts/build_final_colab.py","scripts/evaluate_final.py","prompts/self_check.v1.txt","configs/phase7.runtime.json")


def heldout_context(annotation):
    if annotation["split"] != "held_out":
        raise ValueError("Held-out metadata required")
    def region(box):
        return Region(x0=box[0],y0=box[1],x1=box[2],y1=box[3],source="synthetic_diagnostic")
    return EvidenceContext(original_sha256=annotation["sha256"],image_size=tuple(annotation["image_size"]),mode="metadata_assisted_diagnostic",
        fields={FieldId(name):FieldEvidence(regions=[region(b) for b in boxes],answerability=annotation["answerability"][name],
                    validated=True,complete=True,validation_note="Complete frozen renderer inventory; held-out diagnostic metadata only")
                for name,boxes in annotation["regions"].items()},
        protected_regions=[region(b) for b in annotation["label_regions"].values()]+[region(d["box"]) for d in annotation["distractors"]],
        equations=[ArithmeticRelation.model_validate(r) for r in annotation["relations"]],
        dependency_graph_complete=True,dependency_note="Declared one-item arithmetic and complete repeated-value inventory",
        edit_surface_verified=annotation["capture"]=="clean_render",surface_note="Known white renderer surface; scans ineligible")


def stored_assets():
    notebook = json.loads((ROOT/"notebooks/phase7_colab.ipynb").read_text(encoding="utf-8"))
    tree = ast.parse("".join(notebook["cells"][1]["source"]))
    payload = next(n.value.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant)
                   and any(isinstance(t,ast.Name) and t.id=="BUNDLE" for t in n.targets))
    with zipfile.ZipFile(BytesIO(base64.b64decode(payload))) as archive:
        return {name:archive.read(name) for name in archive.namelist() if name.startswith(PREFIX)}


def prepare_assets():
    path = ROOT/"configs/heldout.manifest.json"
    if path.exists():
        manifest = json.loads(path.read_text())
        names = [PREFIX+row[k+"_path"] for row in manifest["documents"] for k in ("image","evidence")]
        if all((ROOT/name).exists() for name in names):
            return {name:(ROOT/name).read_bytes() for name in names}
        return stored_assets()
    dataset = ROOT/"data/generated/morphbench-india-v1"
    frozen = json.loads((ROOT/"configs/morphbench-india-v1.freeze.json").read_text())
    annotations_path = dataset/"evaluation/held_out/truth.jsonl"
    if digest(annotations_path.read_bytes()) != frozen["files"]["evaluation/held_out/truth.jsonl"]:
        raise ValueError("Held-out annotation file changed")
    assets,documents = {},[]
    allowed = {"split","sha256","image_size","regions","answerability","label_regions","distractors","relations","capture"}
    for line in annotations_path.read_text().splitlines():
        annotation = json.loads(line)
        # Project only metadata; truth/displayed values are never consulted or exported.
        context = heldout_context({k:annotation[k] for k in allowed})
        name = annotation["document_id"]
        image = (dataset/annotation["image_path"]).read_bytes()
        if digest(image) != context.original_sha256:
            raise ValueError("Held-out source changed")
        row = {"document_id":name,"split":"held_out","template_family":annotation["template_family"],
               "dataset_image_path":annotation["image_path"]}
        for kind,relative,data in (("image","images/"+name+".png",image),
                                  ("evidence","evidence/"+name+".json",canonical(context.model_dump(mode="json")))):
            assets[PREFIX+relative] = data
            row[kind+"_path"],row[kind+"_sha256"] = relative,digest(data)
        documents.append(row)
    write_json(path,{"split":"held_out","count":50,"dataset_sha256":frozen["dataset_sha256"],
                     "annotations_sha256":frozen["files"]["evaluation/held_out/truth.jsonl"],"documents":documents})
    return assets


def prepare_protocol():
    frozen_path = ROOT/"configs/final.freeze.json"
    frozen = json.loads(frozen_path.read_text())
    protocol = {"version":"phase7.comparisons.v1","scope":"metadata_assisted_synthetic_only",
                "phase6_freeze_sha256":digest(frozen_path.read_bytes()),
                "manifest_sha256":digest((ROOT/"configs/heldout.manifest.json").read_bytes()),
                "source_sha256":{name:digest((ROOT/name).read_bytes()) for name in SUPPLEMENT_FILES},
                "random_seed":frozen["comparison_protocol"]["random_seed"],
                "random_order_rule":"Sort image groups by minimum test ID, shuffle with seed + integer(source_sha256 first 16 hex digits)",
                "fixed_order":frozen["comparison_protocol"]["fixed_order"],
                "self_check_rule":"One new image/schema read with original prompt, locked review instruction and unverified original raw answer",
                "direct_release":"Vanilla and self-check release their own non-null normalized outputs without claiming verification",
                "transform_release":"Same frozen threshold, supported evidence, no failures and passing relation requirements",
                "physical_cost":"Union of actual keyed reads, plus separately reported warm-up/loading; do not sum shared method costs",
                "core_modified":False,"outputs_inspected_to_choose_rules":False,
                "ablations":{"no_test_selective":"included","no_adaptive_priority":"identical to COVER at frozen max_tests=1",
                             "per_field":"not run; cannot invent measured repeated reads"}}
    path = ROOT/"configs/phase7.protocol.json"
    if path.exists() and json.loads(path.read_text()) != protocol:
        if any((ROOT/"results").glob("phase7*/records/*.json")):
            raise ValueError("Final responses already exist; no protocol changes allowed")
    if not path.exists() or json.loads(path.read_text()) != protocol:
        write_json(path,protocol)
    return protocol


def bundle_source():
    assets = prepare_assets()
    prepare_protocol()
    frozen = json.loads((ROOT/"configs/final.freeze.json").read_text())
    names = tuple(dict.fromkeys((*frozen["source_sha256"],*SUPPLEMENT_FILES,"configs/final.freeze.json",
                                "configs/final.yaml","configs/final.policy.json","configs/phase7.protocol.json","configs/heldout.manifest.json")))
    sources = {name:(ROOT/name).read_bytes() for name in names}
    manifest = json.loads((ROOT/"configs/heldout.manifest.json").read_text())
    for row in manifest["documents"]:
        for kind in ("image","evidence"):
            if digest(assets[PREFIX+row[kind+"_path"]]) != row[kind+"_sha256"]:
                raise ValueError("Held-out asset differs")
    sources.update(assets)
    output = BytesIO()
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,data in sorted(sources.items()):
            info = zipfile.ZipInfo(name,date_time=(2026,12,28,0,0,0)); info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,data)
    return output.getvalue()


def restore_local_assets():
    for name,data in prepare_assets().items():
        path = ROOT/name
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists() and path.read_bytes()!=data:
            raise ValueError("Refusing to overwrite changed held-out assets")
        if not path.exists():
            path.write_bytes(data)


def build_notebook():
    payload = base64.b64encode(bundle_source()).decode("ascii")
    cells = [markdown('''
        # Phase 7 — frozen held-out evaluation

        Fifty held-out invoices from five isolated families. **Metadata-assisted
        synthetic experiment:** generator regions/answerability are diagnostic
        inputs, not a runtime localizer. No truth values are included or scored here.
        Threshold 0.25, COVER/fixed/random cap one follow-up/50s, original prompt,
        reader and risk/release logic remain the Phase 6 freeze. Supplementary
        method rules are locked before any held-out response is generated.

        Run all six comparison methods. Identical image/prompt/model reads are
        shared. Exhaustive reference and self-check add substantial real cost:
        expect about **231 reads**, at most 251 initially, plus one warm-up per
        resumed load. Allow about **three hours plus loading**; some layouts may
        be slower. Nothing buys compute. Use the same Python 3.13/T4 environment
        as calibration so its frozen inference identity matches.

        Run seven cells individually. Checkpoints save each read and each complete
        document. Preserve partial work on quota/disconnection errors. Do not change
        policies, prompts, code or omit difficult pages after seeing outputs.
    '''),code(f'''
        # 1. Restore exact frozen source, comparison supplement and held-out inputs.
        import base64, io, json, os, pathlib, subprocess, sys, zipfile
        PROJECT = pathlib.Path("/content/doppelganger-cover-phase7")
        PROJECT.mkdir(parents=True,exist_ok=True)
        BUNDLE = "{payload}"
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(BUNDLE))) as archive:
            for entry in archive.infolist():
                target = (PROJECT/entry.filename).resolve()
                if not target.is_relative_to(PROJECT.resolve()) or entry.file_size>2_000_000:
                    raise RuntimeError("Unsafe bundled path/size")
                data = archive.read(entry)
                if target.exists() and target.read_bytes()!=data:
                    raise RuntimeError("Existing final source differs; preserve its run and use a new project")
                target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():
                    target.write_bytes(data)
        os.chdir(PROJECT)
        if str(PROJECT) not in sys.path:
            sys.path.insert(0,str(PROJECT))
        os.environ["HF_HOME"]="/content/.cache/huggingface"
        print("Frozen files and fifty held-out sources restored. No truth values.")
    '''),code('''
        # 2. Reuse the pinned GPU dependencies; install only missing/different versions.
        import importlib.metadata as metadata
        import shutil
        if sys.version_info[:2] not in ((3,12),(3,13)) or not shutil.which("nvidia-smi"):
            raise RuntimeError("Use the frozen calibration Python 3.13/T4 environment")
        subprocess.run(["nvidia-smi"],check=True)
        lock="requirements-colab-py313.lock.txt" if sys.version_info[:2]==(3,13) else "requirements-colab.lock.txt"
        missing=[]
        for line in pathlib.Path(lock).read_text().splitlines():
            if "==" not in line or line.lstrip().startswith("#"):
                continue
            name,expected=line.strip().split("==",1)
            try:
                actual=metadata.version(name).split("+")[0]
            except metadata.PackageNotFoundError:
                actual=None
            if actual!=expected:
                missing.append(name)
        if missing:
            print("Installing pinned dependencies:",missing)
            subprocess.check_call([sys.executable,"-m","pip","install","-r",lock])
            print("If prompted, restart then rerun cells 1–3.")
        else:
            print("Pinned dependencies already installed.")
    '''),code('''
        # 3. Verify frozen files, locked method rules and every held-out asset; no model.
        subprocess.run([sys.executable,"-m","scripts.final_eval","--mode","plan",
                        "--run-dir",str(PROJECT/"results/plan")],check=True,timeout=180)
    '''),code('''
        # 4. Existing secret and independent Drive run directory.
        from google.colab import userdata, drive
        try:
            os.environ["HF_TOKEN"]=userdata.get("HF_TOKEN")
        except Exception:
            raise RuntimeError("Enable HF_TOKEN access for this notebook in Colab Secrets") from None
        if not os.environ.get("HF_TOKEN"):
            raise RuntimeError("HF_TOKEN is empty")
        drive.mount("/content/drive")
        RUN_DIR=pathlib.Path("/content/drive/MyDrive/DoppelgangerCOVER/phase7-heldout-v1")
        CACHE_DIR=pathlib.Path("/content/.cache/huggingface")
        from src.phase1 import preflight
        setup=preflight(CACHE_DIR)
        print(json.dumps(setup,indent=2))  # Presence only, never token value.
        if setup["blockers"]:
            raise RuntimeError("Resolve preflight before generation")
    '''),code('''
        # 5. Actual held-out collection. About three hours; keep all checkpoints.
        command=[sys.executable,"-u","-m","scripts.final_eval","--mode","live",
                 "--run-dir",str(RUN_DIR),"--cache-dir",str(CACHE_DIR)]
        completed=subprocess.run(command,timeout=18000)
        if completed.returncode:
            error=RUN_DIR/"last_error.json"
            print(error.read_text() if error.exists() else "Partial run; preserve and export")
            raise RuntimeError("Final run incomplete. Export evidence; do not delete reservations or change frozen settings.")
        print((RUN_DIR/"final_summary.json").read_text())
        print("No accuracy claims here. Independent local scoring follows the returned ZIP.")
    '''),code('''
        # 6. Recompute all method decisions using saved reads, with zero new model calls.
        completed=subprocess.run([sys.executable,"-u","-m","scripts.final_eval","--mode","replay",
                                  "--run-dir",str(RUN_DIR),"--cache-dir",str(CACHE_DIR)],timeout=1800)
        if completed.returncode:
            error=RUN_DIR/"last_error.json"
            print(error.read_text() if error.exists() else "Replay incomplete")
            raise RuntimeError("Preserve/export the replay error")
        replay=json.loads((RUN_DIR/"replay_summary.json").read_text())
        assert replay["new_base_and_transform_calls"]==replay["new_self_check_calls"]==replay["new_warmup_calls"]==0
        assert not replay["model_loaded_this_process"]
        print(json.dumps(replay,indent=2))
    '''),code('''
        # 7. Download complete OR partial genuine evidence for independent scoring.
        from google.colab import files
        output=PROJECT/"phase7-heldout-evidence.zip"
        with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as archive:
            for path in RUN_DIR.rglob("*"):
                if path.is_file():
                    archive.write(path,"run/"+path.relative_to(RUN_DIR).as_posix())
            for folder in ("src","scripts","configs","prompts","data/phase7-heldout"):
                for path in (PROJECT/folder).rglob("*"):
                    if path.is_file() and "__pycache__" not in path.parts:
                        archive.write(path,"source/"+path.relative_to(PROJECT).as_posix())
        files.download(str(output))
    '''),markdown('''
        Return **phase7-heldout-evidence.zip**. G7 remains pending independent
        provenance/budget/replay checks and frozen-label scoring, bootstrap,
        comparison curves and failure inspection. Do not recalibrate from this run.
    ''')]
    return {"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"name":"phase7_colab.ipynb","provenance":[]},
        "accelerator":"GPU","kernelspec":{"name":"python3","display_name":"Python 3"},"language_info":{"name":"python"}},
        "cells":[{**cell,"id":f"phase7-{i:02}"} for i,cell in enumerate(cells)]}


def main():
    restore_local_assets()
    target=ROOT/"notebooks/phase7_colab.ipynb"
    target.write_text(json.dumps(build_notebook(),indent=1)+"\n",encoding="utf-8")
    print(json.dumps({"notebook":str(target),"bytes":target.stat().st_size,"held_out_images":50,
                      "truth_values_embedded":False,"new_model_calls":0}))


if __name__=="__main__":
    main()
