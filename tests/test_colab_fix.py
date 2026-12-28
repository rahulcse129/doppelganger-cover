"""Installer tests use inert source strings; no uploaded model code executes."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def installer():
    spec = importlib.util.spec_from_file_location("tested_colab_fix", ROOT / "notebooks/phase1_adapter_fix.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture_paths(tmp_path, module):
    project, snapshot, run_dir = [tmp_path / name for name in ("project", "snapshot", "run")]
    (project / "src").mkdir(parents=True)
    snapshot.mkdir()
    run_dir.mkdir()
    source = snapshot / "modeling_patram15.py"
    source.write_text("raise RuntimeError('unit fixture must never execute')\n")
    module.REVIEW = {"claimed_revision": "a" * 40,
                     "files": {source.name: hashlib.sha256(source.read_bytes()).hexdigest()}}
    (run_dir / "source_manifest.json").write_text(json.dumps({"revision": "a" * 40}))
    return project, snapshot, run_dir


def test_installer_embeds_the_current_adapter_and_review_inventory():
    module = installer()
    assert module.ADAPTER_SOURCE == (ROOT / "src/patram.py").read_text(encoding="utf-8")
    assert module.REVIEW == json.loads((ROOT / "docs/PATRAM_SOURCE_REVIEW.json").read_text())
    assert len(module.REVIEW["files"]) == 11


def test_install_validates_source_without_executing_it(tmp_path):
    module = installer()
    project, snapshot, run_dir = fixture_paths(tmp_path, module)
    module.install(project, snapshot, run_dir)
    assert (project / "src/patram.py").read_text(encoding="utf-8") == module.ADAPTER_SOURCE
    assert (run_dir / "adapter_source_review.json").exists()


def test_install_rejects_source_mismatch_before_mutating_adapter(tmp_path):
    module = installer()
    project, snapshot, run_dir = fixture_paths(tmp_path, module)
    (snapshot / "modeling_patram15.py").write_text("# changed source")
    with pytest.raises(RuntimeError, match="differs"):
        module.install(project, snapshot, run_dir)
    assert not (project / "src/patram.py").exists()


def test_install_refuses_to_change_a_started_run(tmp_path):
    module = installer()
    project, snapshot, run_dir = fixture_paths(tmp_path, module)
    (run_dir / "run_config.json").write_text("{}")
    with pytest.raises(RuntimeError, match="already exists"):
        module.install(project, snapshot, run_dir)
    assert not (project / "src/patram.py").exists()


def saved_run_fixture(tmp_path, module):
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "scripts").mkdir()
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    hashes = {"patram.py": hashlib.sha256(module.ADAPTER_SOURCE.encode()).hexdigest()}
    for name in ("phase1.py", "schema.py", "phase1_infer.py"):
        path = project / ("scripts" if name == "phase1_infer.py" else "src") / name
        path.write_text("# inert saved-run source " + name)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    (run_dir / "run_config.json").write_text(json.dumps({"adapter_sha256": fingerprint}))
    (run_dir / "adapter_source_review.json").write_text(json.dumps({"adapter_sha256": hashes["patram.py"]}))
    (project / "src/patram.py").write_text("# older embedded adapter")
    return project, run_dir


def test_restore_only_reinstates_exact_saved_run_source_and_keeps_evidence(tmp_path):
    module = installer()
    project, run_dir = saved_run_fixture(tmp_path, module)
    (run_dir / "records").mkdir()
    record = run_dir / "records/inference.json"
    record.write_text("original unit fixture evidence bytes")
    originals = {p: p.read_bytes() for p in run_dir.rglob("*") if p.is_file()}
    module.restore_for_replay(project, run_dir)
    assert (project / "src/patram.py").read_text(encoding="utf-8") == module.ADAPTER_SOURCE
    assert all(p.read_bytes() == data for p, data in originals.items())


@pytest.mark.parametrize("change", ["other_source", "adapter_receipt"])
def test_restore_refuses_source_or_receipt_mismatch_without_changes(tmp_path, change):
    module = installer()
    project, run_dir = saved_run_fixture(tmp_path, module)
    if change == "other_source":
        (project / "src/schema.py").write_text("# changed after inference")
    else:
        (run_dir / "adapter_source_review.json").write_text(json.dumps({"adapter_sha256": "not-this-adapter"}))
    before = (project / "src/patram.py").read_bytes()
    with pytest.raises(RuntimeError):
        module.restore_for_replay(project, run_dir)
    assert (project / "src/patram.py").read_bytes() == before
