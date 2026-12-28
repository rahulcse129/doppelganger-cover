"""CPU-only Phase 3 tests; temporary checkpoint fixtures are not model evidence."""

import ast
from decimal import Decimal
import importlib
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

from PIL import Image
import pytest

from scripts.build_baseline_colab import build_notebook, bundle_source
from src.baseline import checkpoint_key, load_development, read_checkpoint
from src.ingest import ingest_document
from src.normalization import normalize_date, normalize_number, parse_output
from src.phase1 import SetupError, canonical, digest, save_record

ROOT = Path(__file__).resolve().parents[1]


def raw_invoice(**updates):
    values = json.loads((ROOT / "examples/invoice.contract.json").read_text())
    values.update(updates)
    return json.dumps(values)


@pytest.fixture(scope="module")
def development_root(tmp_path_factory):
    root = tmp_path_factory.mktemp("frozen-development")
    with zipfile.ZipFile(BytesIO(bundle_source())) as archive:
        for name in archive.namelist():
            if name.startswith("data/development/runtime/development/"):
                target = root / name.removeprefix("data/development/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
    return root


@pytest.mark.parametrize("value,expected", [
    ("INR 1,23,456.70", "123456.70"), ("Rs. 123,456.70", "123456.70"),
    ("₹0.00", "0.00"), (Decimal("1.234567890123456789"), "1.234567890123456789"),
])
def test_money_normalization_preserves_decimal_precision(value, expected):
    assert normalize_number("total", value) == expected


@pytest.mark.parametrize("value", [True, -1, "INR -10.00", "12,34.50", "NaN", "", "1e9"])
def test_invalid_numeric_formats_are_rejected(value):
    with pytest.raises(ValueError):
        normalize_number("total", value)


@pytest.mark.parametrize("value,expected", [
    ("2026-12-25", "2026-12-25"), ("25 Dec 2026", "2026-12-25"),
    ("25/12/2026", "2026-12-25"), ("12/25/2026", "2026-12-25"),
])
def test_only_unambiguous_dates_are_normalized(value, expected):
    assert normalize_date(value) == expected


def test_ambiguous_dates_are_review_errors_not_native_nulls():
    result = parse_output(raw_invoice(invoice_date="03/04/2026", supplier=None))
    assert result["normalized"]["invoice_date"] is None
    assert result["field_errors"]["invoice_date"]["code"] == "AMBIGUOUS_DATE"
    assert result["native_null_fields"] == ["supplier"]
    assert result["normalized"]["total"] == "11800.00"


def test_json_decimal_numbers_and_currency_actions_are_audited():
    raw = raw_invoice(total="INR 11,800.00", invoice_date="25 Dec 2026").replace('"5"', '1.5')
    result = parse_output(raw)
    assert result["normalized"]["quantity"] == "1.5"
    assert result["actions"]["total"] == {"original": "INR 11,800.00", "normalized": "11800.00"}
    assert result["actions"]["invoice_date"]["normalized"] == "2026-12-25"


@pytest.mark.parametrize("change", ["missing", "extra", "duplicate", "prose", "fence", "nonfinite"])
def test_parser_does_not_repair_invalid_model_structures(change):
    raw = raw_invoice()
    if change == "missing":
        values = json.loads(raw)
        values.pop("total")
        raw = json.dumps(values)
    elif change == "extra":
        raw = raw[:-1] + ', "confidence": 1}'
    elif change == "duplicate":
        raw = raw[:-1] + ', "total": "99"}'
    elif change == "prose":
        raw = "Here is JSON: " + raw
    elif change == "fence":
        raw = "```json\n" + raw + "\n```"
    else:
        raw = raw.replace('"11800.00"', "NaN")
    parsed = parse_output(raw)
    assert parsed["error"] == "INVALID_JSON"
    assert parsed["normalized"] is None


def test_ingestion_preserves_original_and_validates_actual_format(tmp_path):
    source = tmp_path / "misleading-extension.pdf"
    Image.new("RGB", (100, 120), "white").save(source, format="PNG")
    original = source.read_bytes()
    document = ingest_document(source, tmp_path / "inputs")
    assert document.source_format == "PNG"
    assert document.original_sha256 == document.image_sha256 == digest(original)
    assert document.image_path.read_bytes() == source.read_bytes() == original
    assert (document.width, document.height) == (100, 120)


@pytest.mark.parametrize("kind", ["empty", "invalid", "gif", "pixels", "bytes"])
def test_ingestion_rejects_invalid_or_oversized_inputs(tmp_path, kind):
    source = tmp_path / "input"
    if kind in {"empty", "invalid"}:
        source.write_bytes(b"" if kind == "empty" else b"not an image")
    else:
        Image.new("RGB", (20, 20)).save(source, format="GIF" if kind == "gif" else "PNG")
    kwargs = {"max_pixels": 10} if kind == "pixels" else {"max_bytes": 5} if kind == "bytes" else {}
    with pytest.raises(SetupError):
        ingest_document(source, tmp_path / "outputs", **kwargs)
    assert not (tmp_path / "outputs").exists()


@pytest.mark.parametrize("pages", [1, 2])
def test_pdf_is_rasterized_only_when_single_page(tmp_path, pages):
    fitz = pytest.importorskip("pymupdf")
    source = tmp_path / "invoice.pdf"
    with fitz.open() as document:
        for _ in range(pages):
            page = document.new_page(width=200, height=200)
            page.insert_text((20, 40), "Synthetic invoice")
        document.save(source)
    original = source.read_bytes()
    if pages == 2:
        with pytest.raises(SetupError, match="exactly one page"):
            ingest_document(source, tmp_path / "rendered")
    else:
        image = ingest_document(source, tmp_path / "rendered")
        assert image.source_format == "PDF"
        assert image.original_sha256 == digest(original)
        assert image.image_path.read_bytes().startswith(b"\x89PNG")
        assert source.read_bytes() == original


def test_baseline_cache_replays_audited_normalization_and_rejects_changes(tmp_path):
    raw = raw_invoice(total="Rs. 11,800.00")
    record = {"cache_key": "unit-fixture", "origin": "live_patram", "document_id": "unit-only",
              "raw_output": raw, "parsed": parse_output(raw), "error": None, "timed_out": False}
    save_record(tmp_path, record)
    assert read_checkpoint(tmp_path, "unit-fixture", {"document_id": "unit-only"}) == record
    with pytest.raises(SetupError):
        read_checkpoint(tmp_path, "unit-fixture", {"document_id": "different"})
    path = tmp_path / "unit-fixture.json"
    envelope = json.loads(path.read_text())
    envelope["payload"]["parsed"]["normalized"]["total"] = "1.00"
    envelope["payload_sha256"] = digest(canonical(envelope["payload"]))
    path.write_text(json.dumps(envelope))
    with pytest.raises(SetupError):
        read_checkpoint(tmp_path, "unit-fixture", {})


def test_invalid_json_cache_keeps_raw_output_without_inventing_values(tmp_path):
    record = {"cache_key": "invalid-unit", "origin": "live_patram", "raw_output": "bad JSON",
              "parsed": parse_output("bad JSON"), "error": "INVALID_JSON", "timed_out": False}
    save_record(tmp_path, record)
    assert read_checkpoint(tmp_path, "invalid-unit", {})["parsed"]["normalized"] is None


def test_bundle_includes_only_twenty_development_images_and_runtime_sources(tmp_path):
    assert bundle_source(dataset_root=tmp_path / "missing-dataset") == bundle_source()
    with zipfile.ZipFile(BytesIO(bundle_source())) as archive:
        names = archive.namelist()
        images = [name for name in names if name.endswith(".png")]
        assert len(images) == 20
        assert all(name.startswith("data/development/runtime/development/images/") for name in images)
        assert not any("truth.jsonl" in name or "held_out/" in name or "calibration/" in name for name in names)
        assert not any(name.startswith((".env", "models/", "results/")) for name in names)


def test_baseline_notebook_is_current_and_every_cell_compiles():
    notebook = build_notebook()
    assert json.loads((ROOT / "notebooks/phase3_colab.ipynb").read_text()) == notebook
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
            assert cell["outputs"] == []


def test_development_sources_are_pinned_without_loading_labels(tmp_path, development_root):
    spec, inputs = load_development(development_root,
                                    ROOT / "configs/development.manifest.json", tmp_path / "inputs")
    assert len(inputs) == spec["count"] == 20
    assert all(set(row) == {"document_id", "image_path", "sha256"} for row, _ in inputs)


def test_replay_with_no_checkpoints_cannot_load_a_model(tmp_path, monkeypatch, development_root):
    from scripts.baseline import execute
    from src.patram import PatramReader
    monkeypatch.setattr(PatramReader, "load", lambda _: pytest.fail("Replay must never load a model"))
    args = SimpleNamespace(config=ROOT / "configs/phase3.json", run_dir=tmp_path / "run",
                           dataset_root=development_root,
                           manifest=ROOT / "configs/development.manifest.json", mode="replay")
    with pytest.raises(SetupError, match="No original baseline"):
        execute(args)


def test_complete_baseline_checkpoints_replay_identically_without_reader(tmp_path, monkeypatch, development_root):
    import scripts.baseline as runner
    import src.patram as patram

    # This reader is a unit-test double. All artifacts stay in pytest temporary
    # storage; they are never imported as actual inference evidence.
    class UnitOnlyReader:
        calls = 0

        def __init__(self, config, run_dir, cache_dir):
            self.config, self.precision = config, "4bit"

        def load(self):
            return {"gpu": "UNIT_ONLY_NO_MODEL", "total_memory_bytes": 1000000,
                    "precision": "4bit", "compute_dtype": "unit-only", "cuda_version": None}

        def extract(self, path, prompt):
            UnitOnlyReader.calls += 1
            return {"raw_output": raw_invoice(total="INR 11,800.00"), "timed_out": False,
                    "latency_ms": 1.0, "generation_ms": 0.5,
                    "peak_allocated_bytes": 1, "peak_reserved_bytes": 2}

    monkeypatch.setattr(patram, "PatramReader", UnitOnlyReader)
    monkeypatch.setattr(runner, "preflight", lambda _: {"blockers": []})
    monkeypatch.setattr(runner, "prepare_reviewed_model", lambda *args: None)
    args = SimpleNamespace(config=ROOT / "configs/phase3.json", run_dir=tmp_path / "unit-only-run",
                           dataset_root=development_root,
                           manifest=ROOT / "configs/development.manifest.json", mode="live",
                           cache_dir=tmp_path / "cache", review_receipt=ROOT / "configs/patram.source-review.json")
    assert runner.execute(args) == 0
    assert UnitOnlyReader.calls == 21
    predictions = (args.run_dir / "dev_baseline.jsonl").read_bytes()
    original_records = {p: p.read_bytes() for p in (args.run_dir / "records").glob("*.json")}
    monkeypatch.setattr(UnitOnlyReader, "load", lambda _: pytest.fail("Replay loaded a model"))
    args.mode = "replay"
    assert runner.execute(args) == 0
    assert UnitOnlyReader.calls == 21
    assert (args.run_dir / "dev_baseline.jsonl").read_bytes() == predictions
    assert all(p.read_bytes() == data for p, data in original_records.items())
    report = json.loads((args.run_dir / "replay_summary.json").read_text())
    assert report["new_calls_this_process"] == 0
    assert report["cache_hits_this_process"] == 20


@pytest.mark.parametrize("kind,correct,hallucinations,observed", [
    ("native_null", 9, 0, 1), ("invalid_value", 8, 1, 1),
    ("ambiguous_date", 9, 0, 0), ("invalid_json", 0, 0, 0),
])
def test_development_scoring_keeps_native_null_and_invalid_output_distinct(kind, correct, hallucinations, observed):
    from scripts.evaluate_development import compare_fields
    truth = json.loads(raw_invoice())
    states = {field: "supported" for field in truth}
    if kind == "ambiguous_date":
        truth["invoice_date"] = None
        states["invoice_date"] = "ambiguous"
        raw = raw_invoice(invoice_date="03/04/2026")
    else:
        truth["total"] = None
        states["total"] = "absent"
        raw = "bad JSON" if kind == "invalid_json" else raw_invoice(total=None if kind == "native_null" else "guess")
    result = compare_fields(parse_output(raw), {"truth": truth, "answerability": states})
    assert len(result["matching_fields"]) == correct
    assert result["hallucinations"] == hallucinations
    assert result["observed_absent"] == observed
