"""Unit-only fixtures below are invented; they are not saved model predictions."""

from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from src.config import ExperimentConfig, load_config
from src.schema import (
    FieldDecision, FieldId, Invoice, Provenance, Region, Relation,
    TestRecord as AuditTest, VerificationResult,
)

ROOT = Path(__file__).resolve().parents[1]


def invoice_data():
    return json.loads((ROOT / "examples/invoice.contract.json").read_text(encoding="utf-8"))


def decision(**updates):
    data = {
        "raw_value": "11,800.00", "normalized_value": "11800.00",
        "answerability": "supported", "region": None, "risk": 0.2,
        "status": "review", "reasons": ["unit fixture"], "test_ids": [],
    }
    data.update(updates)
    return data


def provenance(**updates):
    data = {
        "mode": "live", "model_id": "bharatgenai/Patram1.5-7B",
        "model_revision": "a" * 40, "precision": "bf16", "prompt_id": "unit-fixture",
        "prompt_sha256": "b" * 64, "config_sha256": "c" * 64,
    }
    data.update(updates)
    return data


def audit_test(**updates):
    data = {
        "test_id": "unit-test-1", "operator": "value_swap", "parameters": {},
        "original_sha256": "d" * 64, "transformed_sha256": "e" * 64,
        "validity": "valid", "validity_reason": "unit fixture", "region": None,
        "relations": [{
            "field_id": "total", "kind": "equals_replacement",
            "expected_value": "12.00", "observed_value": "12.00", "outcome": "pass",
        }],
        "estimated_seconds": 1.0, "latency_ms": 1000.0,
        "inference_record_id": "invented-unit-only-record",
    }
    data.update(updates)
    return data


def result_data():
    return {
        "document_id": "unit-fixture", "original_sha256": "d" * 64,
        "template_family": None, "split": "unseen", "evidence_mode": "runtime",
        "provenance": provenance(), "raw_output": "unit fixture only",
        "fields": {key: decision(normalized_value=value, raw_value=value)
                   for key, value in invoice_data().items()},
        "tests": [], "skip_reasons": [], "errors": [], "latency_ms": 1.0,
    }


def test_decimal_and_date_serialization_preserve_meaning():
    model = Invoice.model_validate(invoice_data())
    assert model.total == Decimal("11800.00")
    assert model.invoice_date == date(2026, 12, 25)
    assert json.loads(model.model_dump_json())["total"] == "11800.00"
    assert Invoice.model_validate_json(model.model_dump_json()) == model
    assert Invoice.model_validate(model.model_dump(round_trip=True)) == model


def test_null_and_zero_are_distinct():
    data = {key.value: None for key in FieldId}
    data["total"] = "0.00"
    model = Invoice.model_validate(data)
    assert model.total == Decimal("0.00")
    assert model.tax_amount is None


@pytest.mark.parametrize("value", [True, False, 1.1, -1, "-0.01", "NaN", "Infinity", "-Infinity", "₹1,000", ""])
def test_unsafe_numeric_coercions_are_rejected(value):
    data = invoice_data()
    data["total"] = value
    with pytest.raises(ValidationError):
        Invoice.model_validate(data)


@pytest.mark.parametrize("value", ["25/12/2026", "01/02/2026", "2026-02-30", "20261225", 1798156800, datetime(2026, 12, 25)])
def test_ambiguous_or_invalid_dates_are_rejected(value):
    data = invoice_data()
    data["invoice_date"] = value
    with pytest.raises(ValidationError):
        Invoice.model_validate(data)


@pytest.mark.parametrize("change", ["omit", "extra", "blank_identifier", "blank_supplier"])
def test_invoice_requires_exact_keys_and_nonblank_text(change):
    data = invoice_data()
    if change == "omit":
        data.pop("total")
    elif change == "extra":
        data["confidence"] = "100%"
    elif change == "blank_identifier":
        data["invoice_number"] = "   "
    else:
        data["supplier"] = ""
    with pytest.raises(ValidationError):
        Invoice.model_validate(data)


def test_release_preserves_original_and_computed_output_is_not_writable():
    reviewed = FieldDecision.model_validate(decision())
    assert reviewed.normalized_value == "11800.00"
    assert reviewed.released_value is None
    accepted = FieldDecision.model_validate(decision(status="accepted"))
    assert accepted.released_value == "11800.00"
    assert FieldDecision.model_validate(accepted.model_dump(round_trip=True)) == accepted
    with pytest.raises(ValidationError):
        FieldDecision.model_validate(decision(released_value="20000.00"))


@pytest.mark.parametrize("updates", [
    {"status": "accepted", "normalized_value": None},
    {"status": "accepted", "risk": None},
    {"status": "accepted", "answerability": "unknown"},
    {"status": "abstain"},
    {"risk": float("nan")},
    {"risk": 1.1},
    {"reasons": []},
    {"test_ids": ["duplicate", "duplicate"]},
])
def test_unsafe_decisions_are_rejected(updates):
    with pytest.raises(ValidationError):
        FieldDecision.model_validate(decision(**updates))


def test_native_abstention_is_preserved():
    model = FieldDecision.model_validate(decision(
        raw_value=None, normalized_value=None, status="abstain", answerability="absent", risk=None,
    ))
    assert model.released_value is None


def test_replay_requires_actual_source_reference_and_pinned_revision():
    with pytest.raises(ValidationError):
        Provenance.model_validate(provenance(mode="replay"))
    with pytest.raises(ValidationError):
        Provenance.model_validate(provenance(model_revision="main"))
    record = Provenance.model_validate(provenance(mode="replay", source_record_id="unit-only"))
    assert record.source_record_id == "unit-only"


@pytest.mark.parametrize("patch", [{"x1": 0}, {"x0": -1}, {"y1": 5}, {"page": 2}, {"x0": 1.5}])
def test_regions_must_be_valid_single_page_rectangles(patch):
    data = {"x0": 5, "y0": 5, "x1": 10, "y1": 10, "source": "patram_proposal"}
    data.update(patch)
    with pytest.raises(ValidationError):
        Region.model_validate(data)


@pytest.mark.parametrize("patch", [
    {"validity": "invalid"}, {"validity": "ineligible"},
    {"inference_record_id": None}, {"transformed_sha256": "d" * 64},
])
def test_invalid_edits_and_missing_inference_cannot_earn_evidence(patch):
    with pytest.raises(ValidationError):
        AuditTest.model_validate(audit_test(**patch))


def test_relation_outcomes_cannot_disagree_with_normalized_values():
    data = audit_test()["relations"][0]
    with pytest.raises(ValidationError):
        Relation.model_validate({**data, "observed_value": "13.00"})
    assert Relation.model_validate({**data, "observed_value": "13.00", "outcome": "fail"})
    assert Relation.model_validate({
        "field_id": "total", "kind": "is_null", "expected_value": None,
        "observed_value": None, "outcome": "pass",
    })


@pytest.mark.parametrize("change", ["missing_field", "unknown_test", "duplicate_test", "source_hash", "truth_box", "bad_normalized_value", "fatal_acceptance"])
def test_audit_integrity_failures_are_rejected(change):
    data = result_data()
    if change == "missing_field":
        data["fields"].pop("supplier")
    elif change == "unknown_test":
        data["fields"]["total"]["test_ids"] = ["not-in-trace"]
    elif change == "duplicate_test":
        data["tests"] = [audit_test(), audit_test()]
    elif change == "source_hash":
        data["tests"] = [audit_test(original_sha256="f" * 64)]
    elif change == "truth_box":
        data["fields"]["total"]["region"] = {
            "x0": 0, "y0": 0, "x1": 10, "y1": 10, "source": "synthetic_diagnostic",
        }
    elif change == "bad_normalized_value":
        data["fields"]["total"]["normalized_value"] = "invented amount"
    else:
        data["errors"] = ["INVALID_JSON"]
        data["fields"]["total"]["status"] = "accepted"
    with pytest.raises(ValidationError):
        VerificationResult.model_validate(data)


def test_complete_audit_preserves_raw_originals_and_roundtrips():
    data = result_data()
    data["tests"] = [audit_test()]
    data["fields"]["total"]["test_ids"] = ["unit-test-1"]
    record = VerificationResult.model_validate(data)
    assert record.fields[FieldId.TOTAL].normalized_value == "11800.00"
    assert record.fields[FieldId.TOTAL].released_value is None
    assert VerificationResult.model_validate(record.model_dump(round_trip=True)) == record


def test_draft_is_valid_but_never_claims_frozen_readiness():
    config = load_config(ROOT / "configs/eval.yaml")
    assert config.scheduler.max_tests == 2
    assert config.policy.release_threshold is None
    assert config.model.revision == "02bef1fe7f87ee19288aacca852a7314567e3d96"
    assert config.model.precision == "4bit"
    assert config.model.custom_code_reviewed is True
    assert config.dataset.status == "frozen"
    assert len(config.dataset.family_assignments) == 10
    assert len(config.blockers()) == 4
    assert config.dataset.counts.held_out == 50


@pytest.mark.parametrize("change", ["freeze_without_threshold", "missing_weight", "negative_budget", "model_substitution", "incomplete_methods", "duplicate_methods", "unknown_config_key"])
def test_config_rejects_unsafe_experiment_changes(change):
    data = deepcopy(load_config(ROOT / "configs/eval.yaml").model_dump(round_trip=True))
    if change == "freeze_without_threshold":
        data["policy"]["frozen"] = True
    elif change == "missing_weight":
        data["scheduler"]["importance"].pop(FieldId.TOTAL)
    elif change == "negative_budget":
        data["scheduler"]["max_tests"] = -1
    elif change == "model_substitution":
        data["model"]["model_id"] = "another-reader"
    elif change == "incomplete_methods":
        data["evaluation"]["methods"].remove("vanilla")
    elif change == "duplicate_methods":
        data["evaluation"]["methods"].append("cover")
    else:
        data["pretend_result"] = True
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(data)


def test_offline_command_exports_schemas_and_blocks_unfrozen_evaluation(tmp_path):
    command = [sys.executable, "-m", "scripts.check_contracts", "--export-schemas", str(tmp_path)]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    report = json.loads(completed.stdout)
    assert report["contract_validation"] == "passed"
    assert report["inference_performed"] is False
    assert report["evaluation_ready"] is False
    invoice_schema = json.loads((tmp_path / "invoice.schema.json").read_text())
    assert invoice_schema["additionalProperties"] is False
    assert {item["type"] for item in invoice_schema["properties"]["total"]["anyOf"]} == {
        "string", "integer", "null",
    }
    result_schema = json.loads((tmp_path / "verification_result.schema.json").read_text())
    assert "released_value" not in result_schema["$defs"]["FieldDecision"]["properties"]
    blocked = subprocess.run(command + ["--require-frozen"], cwd=ROOT, capture_output=True, text=True)
    assert blocked.returncode == 1
