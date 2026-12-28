"""CPU tests only. Invented cache fixtures are never actual model evidence."""

import ast
import base64
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest
from pydantic import ValidationError

from scripts.build_colab import RUNTIME_FILES, build_notebook, bundled_source
from scripts.check_phase1 import check_gate
from scripts.prepare_smoke import prepare_smoke
from src.phase1 import (
    InferenceConfig, SetupError, acknowledge_source_review, canonical,
    choose_precision, digest, load_record, make_cache_key, require_source_review,
    save_record, strict_invoice, write_json,
)

ROOT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40


def config(**updates):
    return InferenceConfig(revision=REVISION, **updates)


def raw_invoice():
    return (ROOT / "examples/invoice.null.contract.json").read_text(encoding="utf-8")


def cache_fixture():
    raw = raw_invoice()
    return {"cache_key": "unit-fixture", "origin": "live_patram", "revision": REVISION,
            "raw_output": raw, "normalized": strict_invoice(raw).model_dump(mode="json"),
            "error": None}


@pytest.mark.parametrize("requested,memory,bf16,expected", [
    ("auto", 40, True, "bf16"), ("auto", 24, False, "fp16"),
    ("auto", 15, False, "4bit"), ("4bit", 15, False, "4bit"),
    ("bf16", 24, True, "bf16"),
])
def test_precision_selection(requested, memory, bf16, expected):
    assert choose_precision(requested, memory, bf16) == expected


@pytest.mark.parametrize("requested,memory,bf16", [
    ("bf16", 24, False), ("bf16", 16, True), ("fp16", 16, False), ("4bit", 8, False),
])
def test_unsupported_hardware_fails_explicitly(requested, memory, bf16):
    with pytest.raises(SetupError):
        choose_precision(requested, memory, bf16)


@pytest.mark.parametrize("patch", [
    {"revision": "main"}, {"model_id": "other/model"}, {"profile_runs": 9},
    {"max_new_tokens": 0}, {"timeout_seconds": -1}, {"precision": "guessed"},
])
def test_inference_configuration_rejects_unpinned_or_invalid_settings(patch):
    data = config().model_dump()
    data.update(patch)
    with pytest.raises(ValidationError):
        InferenceConfig.model_validate(data)


@pytest.mark.parametrize("raw", [
    "```json\n" + raw_invoice() + "\n```", "{}", "Here is JSON: " + raw_invoice(),
    raw_invoice().replace('"total": "0.00"', '"total": 0.01'),
    raw_invoice().replace('"total": "0.00"', '"total": "0.00", "total": "1.00"'),
])
def test_model_json_is_never_silently_repaired(raw):
    with pytest.raises((ValidationError, ValueError)):
        strict_invoice(raw)


def test_cache_is_immutable_and_checks_identity(tmp_path):
    record = cache_fixture()
    save_record(tmp_path, record)
    assert load_record(tmp_path, "unit-fixture", {"revision": REVISION}) == record
    with pytest.raises(SetupError, match="overwrite"):
        save_record(tmp_path, record)
    with pytest.raises(SetupError, match="mismatched"):
        load_record(tmp_path, "unit-fixture", {"revision": "b" * 40})
    assert load_record(tmp_path, "missing", {}) is None


def test_changed_raw_output_is_detected(tmp_path):
    save_record(tmp_path, cache_fixture())
    path = tmp_path / "unit-fixture.json"
    envelope = json.loads(path.read_text())
    envelope["payload"]["raw_output"] = "changed"
    path.write_text(json.dumps(envelope))
    with pytest.raises(SetupError, match="malformed"):
        load_record(tmp_path, "unit-fixture", {})


def test_invalid_json_failure_remains_replayable_without_inventing_values(tmp_path):
    record = {**cache_fixture(), "error": "INVALID_JSON", "raw_output": "bad JSON", "normalized": None}
    save_record(tmp_path, record)
    loaded = load_record(tmp_path, "unit-fixture", {})
    assert loaded["raw_output"] == "bad JSON"
    assert loaded["normalized"] is None


def test_normalized_cache_cannot_disagree_with_raw(tmp_path):
    record = cache_fixture()
    record["normalized"]["total"] = "100.00"
    save_record(tmp_path, record)
    with pytest.raises(SetupError):
        load_record(tmp_path, "unit-fixture", {})


def test_cache_key_includes_every_material_input():
    args = ["image", "prompt", config(), "runtime", "profile/0"]
    key = make_cache_key(*args)
    for index, replacement in enumerate(["image2", "prompt2", config(precision="4bit"), "runtime2", "profile/1"]):
        changed = args.copy()
        changed[index] = replacement
        assert make_cache_key(*changed) != key
    assert make_cache_key(*args) == key


def test_source_review_is_bound_to_exact_files_and_revision(tmp_path):
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    source = snapshot / "modeling_patram15.py"
    source.write_text("# unit-only source fixture\n")
    with pytest.raises(SetupError):
        require_source_review(config(), tmp_path, snapshot)
    write_json(tmp_path / "source_manifest.json", {
        "revision": REVISION, "files": {source.name: digest(source.read_bytes())},
    })
    acknowledge_source_review(config(), tmp_path, snapshot)
    assert require_source_review(config(), tmp_path, snapshot)["reviewed"] is True
    source.write_text("# changed unit-only fixture\n")
    with pytest.raises(SetupError):
        require_source_review(config(), tmp_path, snapshot)


def test_smoke_pages_are_deterministic_and_null_labels_are_separate(tmp_path):
    from PIL import Image
    first = prepare_smoke(tmp_path / "first")
    second = prepare_smoke(tmp_path / "second")
    assert [digest(p.read_bytes()) for p in first] == [digest(p.read_bytes()) for p in second]
    labels = json.loads((first[0].parent / "labels.evaluation-only.json").read_text())
    assert len(labels) == 3
    assert labels[2]["truth"]["invoice_date"] is None
    assert labels[2]["truth"]["tax_amount"] is None
    assert len({item["image_sha256"] for item in labels}) == 3
    for path in first:
        with Image.open(path) as image:
            assert image.size == (1240, 1500)


def test_embedded_bundle_has_only_whitelisted_sources_and_no_predictions():
    source = bundled_source()
    with zipfile.ZipFile(BytesIO(source)) as archive:
        assert set(archive.namelist()) == set(RUNTIME_FILES)
        assert all(not p.startswith(("results/", ".env", ".git/", "models/")) for p in archive.namelist())
        for name in RUNTIME_FILES:
            assert archive.read(name) == (ROOT / name).read_bytes()
    assert bundled_source() == source


def test_every_notebook_cell_compiles_and_outputs_start_empty():
    notebook = build_notebook()
    assert json.loads((ROOT / "notebooks/phase1_colab.ipynb").read_text(encoding="utf-8")) == notebook
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
            assert cell["outputs"] == []
            assert cell["execution_count"] is None
    bootstrap = "".join(notebook["cells"][1]["source"])
    tree = ast.parse(bootstrap)
    bundle = next(node.value.value for node in ast.walk(tree)
                  if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "BUNDLE" for t in node.targets))
    assert base64.b64decode(bundle) == bundled_source()


def test_bootstrap_preserves_a_patched_adapter_across_restart(tmp_path):
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    patched = project / "src/patram.py"
    patched.write_text("# locally patched adapter must survive bootstrap")
    bootstrap = "".join(build_notebook()["cells"][1]["source"])
    bootstrap = bootstrap.replace("/content/doppelganger-cover", project.as_posix())
    completed = subprocess.run([sys.executable, "-c", bootstrap], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert patched.read_text() == "# locally patched adapter must survive bootstrap"
    assert "Preserving existing modified runtime file: src/patram.py" in completed.stdout


def test_gate_with_no_actual_artifacts_is_blocked(tmp_path):
    report = check_gate(tmp_path)
    assert report["g1_status"] == "blocked"
    assert len(report["blockers"]) >= 6


def test_summary_alone_cannot_pass_the_gate(tmp_path):
    write_json(tmp_path / "gpu_profile.json", {
        "completed_smoke_calls": 3, "completed_profile_calls": 10, "errors": [],
        "smoke_comparisons": [{"record_id": str(i), "mismatching_fields": []} for i in range(3)],
    })
    write_json(tmp_path / "manual_review.json", {"reviewed": True, "source_record_ids": ["0", "1", "2"]})
    write_json(tmp_path / "restart_check.json", {
        "original_notebook_session_id": "before", "restarted_notebook_session_id": "after",
    })
    write_json(tmp_path / "resume/fixture.json", {"new_calls": 0, "model_loaded": False})
    report = check_gate(tmp_path)
    assert report["g1_status"] == "blocked"
    assert any("checkpoints" in item for item in report["blockers"])


def test_replay_without_checkpoints_never_calls_a_reader(tmp_path):
    images_dir = tmp_path / "images"
    prepare_smoke(images_dir)
    result = subprocess.run([
        sys.executable, "-m", "scripts.phase1_infer", "--replay-only",
        "--images-dir", str(images_dir), "--run-dir", str(tmp_path / "run"),
    ], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 1
    failure = json.loads(result.stderr)
    assert failure["error_code"] == "CACHE_MISS"
    assert failure["inference_success_claimed"] is False
    assert not (tmp_path / "run" / "records").exists()
