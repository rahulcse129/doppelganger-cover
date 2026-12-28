"""Dataset invariants: reproducibility, leakage, displayed values and freeze integrity."""

import json

import pytest

from scripts.generate import generate
from scripts.validate_dataset import validate_dataset
from src.dataset import LAYOUTS, PROFILES, indian_number, render_document
from src.phase1 import canonical, digest

SMALL_COUNTS = {"development": 2, "calibration": 3, "held_out": 5}


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic-invoices") / "dataset"
    generate(root, counts=SMALL_COUNTS)
    return root


def test_family_isolation_and_runtime_boundary(dataset):
    report = validate_dataset(dataset)
    assert report["total_documents"] == 10
    assert report["counts"] == SMALL_COUNTS
    assert len(report["families"]) == 10
    assert report["family_leakage"] is False
    for path in (dataset / "runtime").rglob("inputs.jsonl"):
        for line in path.read_text().splitlines():
            assert set(json.loads(line)) == {"document_id", "image_path", "sha256"}
    assert not list((dataset / "runtime").rglob("*truth*"))


def test_generation_is_reproducible_and_refuses_changed_seed(dataset, tmp_path):
    report = generate(tmp_path / "second", counts=SMALL_COUNTS)
    original = validate_dataset(dataset)
    assert report["dataset_sha256"] == original["dataset_sha256"]
    assert generate(dataset, counts=SMALL_COUNTS) == original
    with pytest.raises(ValueError, match="Frozen dataset differs"):
        generate(dataset, seed=123, counts=SMALL_COUNTS)


@pytest.mark.parametrize("index", range(len(PROFILES)))
def test_each_profile_has_consistent_diagnostic_metadata(index):
    image, annotation = render_document(LAYOUTS[0], 20261225, index)
    assert image.startswith(b"\x89PNG")
    assert annotation["profile"] == PROFILES[index]
    assert render_document(LAYOUTS[0], 20261225, index)[0] == image
    assert annotation["minimum_value_font_size"] >= 18
    if annotation["profile"] == "absent_tax":
        assert annotation["truth"]["tax_rate"] is None
        assert annotation["regions"]["tax_amount"] == []
        assert "subtotal" in annotation["dependencies"]["tax_amount"]
    if annotation["profile"] == "ambiguous_date":
        assert annotation["truth"]["invoice_date"] is None
        assert annotation["answerability"]["invoice_date"] == "ambiguous"
        assert len(annotation["regions"]["invoice_date"]) == 1
    if annotation["profile"] == "repeated_total":
        assert len(annotation["regions"]["total"]) == 2
    if annotation["profile"] == "zero_amounts":
        assert annotation["truth"]["total"] == "0.00"


def test_money_grouping_is_indian_and_preserves_precision():
    assert indian_number("1234567.80") == "12,34,567.80"
    assert indian_number("0.00") == "0.00"


def altered_copy(dataset, tmp_path, mutate):
    import shutil
    root = tmp_path / "altered"
    shutil.copytree(dataset, root)
    mutate(root)
    # Recompute container hashes deliberately to exercise semantic validation.
    freeze = json.loads((root / "freeze.json").read_text())
    freeze["files"] = {p.relative_to(root).as_posix(): digest(p.read_bytes())
                       for p in root.rglob("*") if p.is_file() and p.name != "freeze.json"}
    freeze["dataset_sha256"] = digest(canonical({k: freeze[k] for k in ("specification", "files")}))
    (root / "freeze.json").write_text(json.dumps(freeze))
    return root


def mutate_truth(root, edit):
    path = root / "evaluation/development/truth.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    edit(records[0])
    path.write_text("".join(json.dumps(row) + "\n" for row in records))


@pytest.mark.parametrize("case", ["family_leak", "label", "out_of_bounds", "parent_leak", "runtime_truth", "dependency", "label_box"])
def test_semantic_failures_cannot_hide_behind_rehashed_manifests(dataset, tmp_path, case):
    def mutate(root):
        if case == "runtime_truth":
            path = root / "runtime/development/inputs.jsonl"
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows[0]["truth"] = {"total": "42.00"}
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        elif case == "parent_leak":
            parent = json.loads((root / "evaluation/held_out/truth.jsonl").read_text().splitlines()[0])["document_id"]
            mutate_truth(root, lambda row: row.update(parent_document_id=parent))
        elif case == "family_leak":
            mutate_truth(root, lambda row: row.update(template_family="boxed_nine_grid"))
        elif case == "label":
            mutate_truth(root, lambda row: row["truth"].update(total="999.00"))
        elif case == "dependency":
            mutate_truth(root, lambda row: row["dependencies"].update(total=[]))
        elif case == "label_box":
            mutate_truth(root, lambda row: row["label_regions"].update(total=[-1, 0, 4, 20]))
        else:
            mutate_truth(root, lambda row: row["regions"].update(total=[[0, 0, 99999, 99999]]))
    root = altered_copy(dataset, tmp_path, mutate)
    with pytest.raises(ValueError):
        validate_dataset(root)


def test_frozen_source_bytes_cannot_be_changed(dataset, tmp_path):
    import shutil
    root = tmp_path / "corrupted"
    shutil.copytree(dataset, root)
    image = next((root / "runtime").rglob("*.png"))
    image.write_bytes(image.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="checksum"):
        validate_dataset(root)


def test_runtime_handoff_archive_excludes_evaluation_labels(dataset, tmp_path):
    import zipfile
    from scripts.package_dataset import package_dataset
    full, runtime = package_dataset(dataset, tmp_path / "packages")
    with zipfile.ZipFile(full) as archive:
        assert "freeze.json" in archive.namelist()
        assert "evaluation/development/truth.jsonl" in archive.namelist()
    with zipfile.ZipFile(runtime) as archive:
        assert all(name.startswith("runtime/") for name in archive.namelist())
        assert not any("truth" in name or "evaluation" in name for name in archive.namelist())
