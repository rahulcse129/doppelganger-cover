"""CPU operator construction/oracle tests. Invented observations never count as model evidence."""

from copy import deepcopy
from decimal import Decimal
import json

from PIL import Image, ImageChops
import pytest
from pydantic import ValidationError

from scripts.operator_diagnostics import synthetic_context
from src.dataset import LAYOUTS, render_document
from src.normalization import parse_output
from src.operators import distractor, evidence_drop, value_swap
from src.operators.base import ExpectedRelation, TransformResult
from src.oracle import compare, evaluate
from src.phase1 import digest


@pytest.fixture
def source(tmp_path):
    image, annotation = render_document(LAYOUTS[0], 20261225, 0)
    annotation["sha256"] = digest(image)
    path = tmp_path / "original" / "invoice.png"
    path.parent.mkdir()
    path.write_bytes(image)
    return path, synthetic_context(annotation), annotation["truth"], tmp_path / "copies"


def test_valueswap_preserves_original_and_all_unmasked_pixels(source):
    path, context, baseline, output = source
    before = path.read_bytes()
    result = value_swap.apply(path, context, baseline, {"invoice_number": "VS-00000001"}, output)
    assert result.validity == "valid", result.reason
    assert path.read_bytes() == before
    assert result.transformed_sha256 != digest(before)
    assert len(result.relations) == 9
    assert all(relation.kind == "equals_baseline" for relation in result.relations if relation.field_id != "invoice_number")
    with Image.open(path) as original, Image.open(result.transformed_path) as copy, Image.open(result.mask_path) as mask:
        difference = ImageChops.difference(original.convert("RGB"), copy.convert("RGB"))
        for band in difference.split():
            assert ImageChops.multiply(band, ImageChops.invert(mask)).getbbox() is None
    repeated = value_swap.apply(path, context, baseline, {"invoice_number": "VS-00000001"}, output)
    assert repeated == result


def test_arithmetic_valueswap_requires_complete_consistent_component(source):
    path, context, baseline, output = source
    denied = value_swap.apply(path, context, baseline, {"total": "999.00"}, output)
    assert denied.validity == "ineligible"
    assert "DEPENDENT_FIELDS" in denied.reason
    replacements = {"quantity": "19", "unit_rate": "1.23", "subtotal": "23.37", "tax_rate": "19", "tax_amount": "4.44", "total": "27.81"}
    result = value_swap.apply(path, context, baseline, replacements, output)
    assert result.validity == "valid", result.reason
    assert len(result.changed_fields) == 6
    assert sum(relation.kind == "equals_replacement" for relation in result.relations) == 6
    replacements["total"] = "999.00"
    assert "BREAKS_DECLARED_ARITHMETIC" in value_swap.apply(path, context, baseline, replacements, output).reason


def test_evidencedrop_removes_derivable_and_repeated_total_evidence(tmp_path):
    image, annotation = render_document(LAYOUTS[0], 20261225, 8)
    annotation["sha256"] = digest(image)
    path = tmp_path / "original.png"
    path.write_bytes(image)
    context = synthetic_context(annotation)
    result = evidence_drop.apply(path, context, annotation["truth"], "total", tmp_path / "copies")
    assert result.validity == "valid", result.reason
    assert set(result.changed_fields) == {"quantity", "unit_rate", "subtotal", "tax_rate", "tax_amount", "total"}
    assert len(result.boxes) == 7
    assert sum(relation.kind == "is_null" for relation in result.relations) == 6
    with Image.open(result.transformed_path) as copy:
        for box in context.fields["total"].regions:
            region = copy.crop((box.x0, box.y0, box.x1, box.y1))
            assert region.getextrema() == ((255, 255), (255, 255), (255, 255))


def test_distractor_shift_rejects_related_changes_and_preserves_target(source):
    path, context, baseline, output = source
    result = distractor.apply(path, context, baseline, "total", {"supplier": "Nila Supply"}, output)
    assert result.validity == "valid", result.reason
    assert any(r.field_id == "total" and r.kind == "equals_baseline" and r.expected_value == baseline["total"] for r in result.relations)
    denied = distractor.apply(path, context, baseline, "supplier", {"supplier": "Nila Supply"}, output)
    assert denied.validity == "ineligible" and "SHARES_TARGET_DEPENDENCY" in denied.reason


@pytest.mark.parametrize("case", ["graph", "localization", "complete", "surface", "bounds", "protected", "source_hash", "unchanged", "runtime_gold"])
def test_ineligible_cases_never_create_a_test_copy(source, case):
    path, context, baseline, output = source
    data = context.model_dump(round_trip=True)
    replacements = {"invoice_number": "VS-00000001"}
    if case == "graph":
        data["dependency_graph_complete"] = False
    elif case == "localization":
        data["fields"]["invoice_number"]["validated"] = False
    elif case == "complete":
        data["fields"]["invoice_number"]["complete"] = False
    elif case == "surface":
        data["edit_surface_verified"] = False
    elif case == "bounds":
        data["fields"]["invoice_number"]["regions"][0]["x1"] = 99999
    elif case == "protected":
        data["protected_regions"].append(deepcopy(data["fields"]["invoice_number"]["regions"][0]))
    elif case == "source_hash":
        data["original_sha256"] = "a" * 64
    elif case == "unchanged":
        replacements["invoice_number"] = baseline["invoice_number"]
    else:
        data["mode"] = "runtime"
        with pytest.raises(ValidationError, match="Synthetic gold"):
            type(context).model_validate(data)
        return
    context = type(context).model_validate(data)
    result = value_swap.apply(path, context, baseline, replacements, output)
    assert result.validity == "ineligible", result.reason
    assert not output.exists()


def test_failed_construction_is_distinct_from_ineligibility(source):
    path, context, baseline, output = source
    result = value_swap.apply(path, context, baseline, {"invoice_number": "W" * 500}, output)
    assert result.validity == "invalid" and result.reason == "REPLACEMENT_DOES_NOT_FIT_LEGIBLY"
    assert result.transformed_path is None and not output.exists()


def test_drop_skips_an_already_absent_target(tmp_path):
    image, annotation = render_document(LAYOUTS[0], 20261225, 5)
    annotation["sha256"] = digest(image)
    path = tmp_path / "source.png"
    path.write_bytes(image)
    result = evidence_drop.apply(path, synthetic_context(annotation), annotation["truth"], "supplier", tmp_path / "copies")
    assert result.validity == "ineligible"


def test_numeric_oracle_equivalence_and_explicit_money_tolerance():
    assert compare("total", "1.00", "1.0")[0] is True
    assert compare("total", "1.00", "1.004", Decimal("0.005"))[0] is True
    assert compare("total", "1.00", "1.006", Decimal("0.005"))[0] is False
    assert compare("quantity", "1", "1.004", Decimal("0.005"))[0] is False
    assert compare("invoice_number", "001", "1")[0] is False
    assert compare("total", "NaN", "1")[0] is False


def test_oracle_requires_native_null_and_records_real_observed_value():
    transform = TransformResult("unit-only", "evidence_drop", "valid", "unit fixture", "a"*64,
                                "metadata_assisted_diagnostic", relations=(ExpectedRelation("invoice_date", "is_null", None),))
    invoice = {"invoice_number": "X", "invoice_date": None, "supplier": None, "quantity": None,
               "unit_rate": None, "subtotal": None, "tax_rate": None, "tax_amount": None, "total": None}
    explicit = parse_output(json.dumps(invoice))
    assert evaluate(transform, explicit)["not_evaluated"] == 1
    assert evaluate(transform, explicit, "unit-test-only-observation")["passed"] == 1
    invoice["invoice_date"] = "03/04/2026"
    ambiguous = parse_output(json.dumps(invoice))
    assert evaluate(transform, ambiguous, "unit-test-only-observation")["failed"] == 1
    transform = TransformResult("unit-only", "value_swap", "valid", "unit fixture", "a"*64,
                                "metadata_assisted_diagnostic", relations=(ExpectedRelation("total", "equals_replacement", "1.00"),))
    invoice["invoice_date"], invoice["total"] = None, "1.004"
    report = evaluate(transform, parse_output(json.dumps(invoice)), "unit-test-only", Decimal("0.005"))
    assert report["passed"] == 1
    assert report["relations"][0]["observed_value"] == "1.004"
    assert report["relations"][0]["numeric_delta"] == "0.004"


def test_invalid_edits_and_invalid_model_json_cannot_pass_an_oracle():
    relation = ExpectedRelation("total", "equals_replacement", "1.00")
    transform = TransformResult("unit-only", "value_swap", "invalid", "bad edit", "a"*64,
                                "metadata_assisted_diagnostic", relations=(relation,))
    assert evaluate(transform, {}, "unit-test-only")["not_evaluated"] == 1
    transform = TransformResult("unit-only", "value_swap", "valid", "unit fixture", "a"*64,
                                "metadata_assisted_diagnostic", relations=(relation,))
    assert evaluate(transform, parse_output("bad JSON"), "unit-test-only")["not_evaluated"] == 1


def test_valueswap_oracle_detects_a_stale_answer_and_keeps_baseline_unchanged(source):
    path, context, baseline, output = source
    original_baseline = deepcopy(baseline)
    transform = value_swap.apply(path, context, baseline, {"invoice_number": "VS-00000001"}, output)
    stale = evaluate(transform, parse_output(json.dumps(baseline)), "unit-only-observation")
    assert stale["failed"] == 1 and stale["passed"] == 8
    updated = {**baseline, "invoice_number": "VS-00000001"}
    passed = evaluate(transform, parse_output(json.dumps(updated)), "unit-only-observation")
    assert passed["passed"] == 9 and passed["failed"] == 0
    assert baseline == original_baseline


@pytest.mark.parametrize("asset", ["mask", "image", "audit"])
def test_copy_mask_and_audit_collisions_are_not_overwritten(source, asset):
    path, context, baseline, output = source
    result = value_swap.apply(path, context, baseline, {"invoice_number": "VS-00000001"}, output)
    from pathlib import Path
    target = Path(result.mask_path) if asset == "mask" else Path(result.transformed_path) if asset == "image" else output / (result.test_id + ".json")
    target.write_bytes(b"modified artifact")
    retry = value_swap.apply(path, context, baseline, {"invoice_number": "VS-00000001"}, output)
    assert retry.validity == "invalid" and "COLLISION" in retry.reason
    assert target.read_bytes() == b"modified artifact"


@pytest.mark.parametrize("missing", ["regions", "validation_note"])
def test_distractor_requires_target_evidence_not_just_an_answerability_flag(source, missing):
    path, context, baseline, output = source
    data = context.model_dump(round_trip=True)
    data["fields"]["total"][missing] = [] if missing == "regions" else ""
    context = type(context).model_validate(data)
    result = distractor.apply(path, context, baseline, "total", {"supplier": "Nila Supply"}, output)
    assert result.validity == "ineligible" and result.reason == "TARGET_NOT_ANSWERABLE_OR_VALIDATED"
