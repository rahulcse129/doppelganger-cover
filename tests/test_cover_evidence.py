"""Independent review preserves actual byte hashes while checking decoded pixels."""

from dataclasses import replace
import json
from pathlib import Path

from PIL import Image
import pytest

from scripts.review_cover_pilot import verify_construction
from src.operators.base import ExpectedRelation, TransformResult
from src.phase1 import digest


@pytest.fixture
def encoded_copy(tmp_path):
    local = tmp_path / "local"
    remote = tmp_path / "remote"
    local.mkdir()
    remote.mkdir()
    image = Image.new("RGB", (50, 50), "white")
    image.putpixel((25, 25), (0, 0, 0))
    mask = Image.new("L", (50, 50), 255)
    for folder, level in ((local, 0), (remote, 9)):
        image.save(folder / "unit.png", compress_level=level)
        mask.save(folder / "unit.mask.png", compress_level=level)
    transform = TransformResult("unit", "value_swap", "valid", "UNIT_ONLY", "a"*64,
                                "metadata_assisted_diagnostic",
                                transformed_path=str(local / "unit.png"), mask_path=str(local / "unit.mask.png"),
                                transformed_sha256=digest((local / "unit.png").read_bytes()),
                                mask_sha256=digest((local / "unit.mask.png").read_bytes()),
                                relations=(ExpectedRelation("invoice_number", "equals_replacement", "UNIT"),))
    actual = replace(transform, transformed_path=str(remote / "unit.png"), mask_path=str(remote / "unit.mask.png"),
                     transformed_sha256=digest((remote / "unit.png").read_bytes()),
                     mask_sha256=digest((remote / "unit.mask.png").read_bytes()))
    (remote / "unit.json").write_text(json.dumps(actual.to_dict()))
    return transform, remote


def test_different_png_compression_requires_identical_pixels_and_actual_hashes(encoded_copy):
    transform, remote = encoded_copy
    verified, variant = verify_construction(transform, remote)
    assert variant and verified.transformed_sha256 != transform.transformed_sha256
    assert verified.transformed_sha256 == digest((remote / "unit.png").read_bytes())
    assert verified.mask_sha256 == digest((remote / "unit.mask.png").read_bytes())


@pytest.mark.parametrize("kind", ["image", "mask", "audit_hash", "expectation"])
def test_changed_pixels_masks_hashes_or_relations_are_rejected(encoded_copy, kind):
    transform, remote = encoded_copy
    if kind in {"image", "mask"}:
        path = remote / ("unit.png" if kind == "image" else "unit.mask.png")
        with Image.open(path) as source:
            image = source.copy()
        image.putpixel((0, 0), (1, 1, 1) if kind == "image" else 0)
        image.save(path)
    else:
        path = remote / "unit.json"
        audit = json.loads(path.read_text())
        if kind == "audit_hash":
            audit["transformed_sha256"] = transform.transformed_sha256
        else:
            audit["relations"][0]["expected_value"] = "CHANGED"
        path.write_text(json.dumps(audit))
    with pytest.raises(ValueError):
        verify_construction(transform, remote)
