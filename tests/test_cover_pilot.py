"""Notebook isolation and complete pilot integration using labelled CPU unit readers."""

import ast
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

from scripts.build_cover_colab import ROOT, build_notebook, bundle_source, restore_local_assets
from scripts.cover_pilot import execute, load_pilot
from src.phase1 import SetupError, digest
from src.shared_inference import exclusive_run


def arguments(tmp_path, mode="plan"):
    return SimpleNamespace(mode=mode, config=ROOT / "configs/phase3.json",
                           pilot_config=ROOT / "configs/phase5-pilot.json",
                           manifest=ROOT / "configs/phase5-pilot.manifest.json",
                           data_root=ROOT / "data/phase5-pilot", run_dir=tmp_path / "unit-pilot",
                           cache_dir=tmp_path / "cache", review_receipt=ROOT / "configs/patram.source-review.json")


@pytest.fixture(autouse=True)
def restored_pilot():
    restore_local_assets()


def test_notebook_is_current_compiles_and_packages_only_fixed_development_assets():
    notebook = build_notebook()
    assert json.loads((ROOT / "notebooks/phase5_colab.ipynb").read_text()) == notebook
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
            assert not cell["outputs"] and cell["execution_count"] is None
    with zipfile.ZipFile(BytesIO(bundle_source())) as archive:
        images = [name for name in archive.namelist() if name.endswith(".png")]
        assert len(images) == 5
        assert all(name.startswith("data/phase5-pilot/images/") for name in images)
        assert not any(name.startswith(("results/", "models/", ".env")) or "truth.jsonl" in name
                       or "/calibration/" in name or "/held_out/" in name for name in archive.namelist())
        for name in archive.namelist():
            if name.startswith("data/phase5-pilot/evidence/"):
                context = json.loads(archive.read(name))
                assert context["mode"] == "metadata_assisted_diagnostic" and "truth" not in context
        baselines = [json.loads(archive.read(name)) for name in archive.namelist()
                     if name.startswith("data/phase5-pilot/baseline/")]
        assert len(baselines) == 5 and all(record["origin"] == "live_patram" for record in baselines)


def test_cpu_plan_uses_real_saved_baselines_but_makes_no_new_calls(tmp_path, monkeypatch):
    import src.patram as patram
    monkeypatch.setattr(patram.PatramReader, "load", lambda _: pytest.fail("Plan loaded a model"))
    args = arguments(tmp_path)
    assert execute(args) == 0
    report = json.loads((args.run_dir / "plan.json").read_text())
    assert report["baseline_reused"] == 5 and report["followup_calls"] == 0
    states = [test["validity"] for row in report["candidates"] for test in row["tests"]]
    assert states.count("valid") == 11 and states.count("ineligible") == 4


def test_pilot_live_resume_and_replay_state_machine_with_unit_only_reader(tmp_path, monkeypatch):
    import scripts.cover_pilot as runner
    import src.patram as patram
    from src.cover import candidate_pool
    from src.phase1 import load_inference_config
    args = arguments(tmp_path, "live")
    _, inputs = load_pilot(args.manifest, args.data_root)
    config = load_inference_config(args.config)
    responses = {}
    for row, source, original, context in inputs:
        responses[row["original_sha256"]] = original["raw_output"]
        for candidate in candidate_pool(source, context, original["parsed"]["normalized"], tmp_path / "unit-copies"):
            if candidate.transform.validity != "valid":
                continue
            values = dict(original["parsed"]["normalized"])
            for relation in candidate.transform.relations:
                values[relation.field_id] = relation.expected_value
            responses[candidate.transform.transformed_sha256] = json.dumps(values)

    class UnitOnlyReader:
        calls, loads = 0, 0
        def __init__(self, config, run_dir, cache_dir):
            self.config = config
        def load(self):
            UnitOnlyReader.loads += 1
            return {"gpu": "UNIT_ONLY_NO_MODEL", "total_memory_bytes": 1000, "precision": "4bit",
                    "compute_dtype": "unit", "cuda_version": "unit"}
        def extract(self, image, prompt):
            UnitOnlyReader.calls += 1
            return {"raw_output": responses[digest(Path(image).read_bytes())], "timed_out": False, "latency_ms": 1000}

    monkeypatch.setattr(patram, "PatramReader", UnitOnlyReader)
    monkeypatch.setattr(runner, "preflight", lambda _: {"blockers": []})
    monkeypatch.setattr(runner, "prepare_reviewed_model", lambda *args: None)
    assert execute(args) == 0
    live = json.loads((args.run_dir / "pilot_summary.json").read_text())
    assert live["new_followup_calls"] == 8 and live["new_warmup_calls"] == 1
    assert UnitOnlyReader.calls == 9 and UnitOnlyReader.loads == 1
    originals = {path.name: json.loads(path.read_text()) for path in (args.run_dir / "documents").glob("*.json")}
    assert not any(field["status"] == "accepted" for result in originals.values() for field in result["fields"].values())
    monkeypatch.setattr(UnitOnlyReader, "load", lambda _: pytest.fail("Replay/resume loaded model"))
    assert execute(args) == 0  # Completed live resume also reuses records, no warm-up.
    args.mode = "replay"
    assert execute(args) == 0
    replay = json.loads((args.run_dir / "replay_summary.json").read_text())
    assert replay["new_followup_calls"] == replay["new_warmup_calls"] == 0
    assert replay["cache_hits"] == 8 and not replay["model_loaded_this_process"]
    for path in (args.run_dir / "documents").glob("*.json"):
        result = json.loads(path.read_text())
        assert result["tests"] == originals[path.name]["tests"]
        assert result["fields"] == originals[path.name]["fields"]
    # The independent evidence gate must reject this CPU fixture's GPU metadata.
    from scripts.review_cover_pilot import review
    import shutil
    evidence = tmp_path / "unit-export"
    shutil.copytree(args.run_dir, evidence / "run")
    with zipfile.ZipFile(BytesIO(bundle_source())) as archive:
        for name in archive.namelist():
            if name.startswith(("src/", "scripts/", "configs/", "prompts/", "data/phase5-pilot/")):
                target = evidence / "source" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
    with pytest.raises(ValueError, match="actual T4"):
        review(evidence)


def test_replay_without_real_pilot_is_blocked_before_any_model(tmp_path, monkeypatch):
    import src.patram as patram
    monkeypatch.setattr(patram.PatramReader, "load", lambda _: pytest.fail("Replay loaded model"))
    with pytest.raises(SetupError, match="saved live request"):
        execute(arguments(tmp_path, "replay"))


def test_concurrent_workers_cannot_spend_same_budget(tmp_path):
    lock = tmp_path / "unit.lock"
    with exclusive_run(lock):
        with pytest.raises(SetupError, match="owns this run"):
            with exclusive_run(lock):
                pytest.fail("Concurrent worker entered")
    assert not lock.exists()
