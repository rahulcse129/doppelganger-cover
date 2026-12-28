"""Immutable CPU test-copy construction and validity auditing, without inference."""

from dataclasses import asdict, dataclass, field
from decimal import Decimal
import io
import json
from pathlib import Path
from typing import Literal

from PIL import Image, ImageChops, ImageDraw, ImageFont, __version__ as PILLOW_VERSION

from src.evidence import EvidenceContext, intersects, rectangle
from src.phase1 import canonical, digest, write_json
from src.schema import FieldId, Invoice


@dataclass(frozen=True)
class ExpectedRelation:
    field_id: str
    kind: Literal["equals_replacement", "equals_baseline", "is_null"]
    expected_value: str | None

    def __post_init__(self):
        FieldId(self.field_id)
        if self.kind not in {"equals_replacement", "equals_baseline", "is_null"}:
            raise ValueError("Unknown relation kind")
        if (self.kind == "is_null") != (self.expected_value is None):
            raise ValueError("Only is_null relations have null expectations")


@dataclass(frozen=True)
class TransformResult:
    test_id: str
    operator: str
    validity: Literal["valid", "ineligible", "invalid"]
    reason: str
    original_sha256: str
    evidence_mode: str
    transformed_sha256: str | None = None
    transformed_path: str | None = None
    mask_path: str | None = None
    mask_sha256: str | None = None
    changed_fields: tuple[str, ...] = ()
    relations: tuple[ExpectedRelation, ...] = ()
    boxes: tuple[tuple[int, int, int, int], ...] = ()
    parameters: dict = field(default_factory=dict)
    inference_performed: bool = False

    def to_dict(self):
        return asdict(self)


class ConstructionError(ValueError):
    pass


def canonical_values(values):
    return Invoice.model_validate(values).model_dump(mode="json")


def source_guard(path, context):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 20 * 1024**2:
        raise ConstructionError("INVALID_SOURCE")
    original = path.read_bytes()
    if digest(original) != context.original_sha256:
        raise ConstructionError("SOURCE_HASH_MISMATCH")
    with Image.open(io.BytesIO(original)) as source:
        if source.format not in {"PNG", "JPEG"} or source.mode not in {"RGB", "L"} or getattr(source, "n_frames", 1) != 1:
            raise ConstructionError("UNSUPPORTED_EDIT_SOURCE")
        if source.size != context.image_size or source.width * source.height > 20_000_000:
            raise ConstructionError("IMAGE_DIMENSIONS_MISMATCH")
        image = source.convert("RGB")
    if not context.dependency_graph_complete or not context.dependency_note.strip():
        raise ConstructionError("DEPENDENCIES_UNVERIFIED")
    if not context.edit_surface_verified or not context.surface_note.strip():
        raise ConstructionError("EDIT_SURFACE_UNVERIFIED")
    boxes = [rectangle(region) for item in context.fields.values() for region in item.regions]
    boxes += [rectangle(region) for region in context.protected_regions]
    for box in boxes:
        if not (0 <= box[0] < box[2] <= image.width and 0 <= box[1] < box[3] <= image.height):
            raise ConstructionError("REGION_OUT_OF_BOUNDS")
    return original, image


def require_fields(context, fields):
    for name in fields:
        item = context.fields[name]
        if not item.validated or not item.complete or not item.validation_note.strip():
            raise ConstructionError("LOCALIZATION_OR_OCCURRENCE_COVERAGE_UNVERIFIED")
        if item.answerability.value in {"unknown", "ambiguous", "illegible"}:
            raise ConstructionError("FIELD_NOT_RELIABLY_LOCALIZED")
        if item.answerability.value == "supported" and not item.regions:
            raise ConstructionError("MISSING_DIRECT_REGION")
        if len({rectangle(r) for r in item.regions}) != len(item.regions):
            raise ConstructionError("DUPLICATE_REGIONS")


def invariants(context, baseline, excluded):
    result = []
    for name, item in context.fields.items():
        if (name not in excluded and item.answerability.value == "supported" and item.validated
                and item.complete and item.regions and item.validation_note.strip() and baseline[name.value] is not None):
            result.append(ExpectedRelation(name.value, "equals_baseline", baseline[name.value]))
    return result


def selected_boxes(image, context, edited, padding=4):
    boxes = []
    protected = [rectangle(r) for r in context.protected_regions]
    protected += [rectangle(r) for name, item in context.fields.items() if name not in edited for r in item.regions]
    for name in sorted(edited):
        for region in context.fields[name].regions:
            raw = rectangle(region)
            box = (max(0, raw[0] - padding), max(0, raw[1] - padding), min(image.width, raw[2] + padding), min(image.height, raw[3] + padding))
            if any(intersects(box, other) for other in protected):
                raise ConstructionError("EDIT_OVERLAPS_PROTECTED_EVIDENCE")
            if any(intersects(box, previous[1]) for previous in boxes):
                raise ConstructionError("EDIT_REGIONS_OVERLAP")
            # The white-background constructor is intentionally limited. Border
            # pixels must actually support the declared clean edit surface.
            corners = [image.getpixel(point) for point in ((box[0], box[1]), (box[2]-1, box[1]),
                                                          (box[0], box[3]-1), (box[2]-1, box[3]-1))]
            if any(min(pixel) < 248 for pixel in corners):
                raise ConstructionError("NONUNIFORM_EDIT_BACKGROUND")
            boxes.append((name, box))
    if not boxes:
        raise ConstructionError("NO_EDITABLE_EVIDENCE")
    return boxes


def render_replacement(draw, value, box):
    x0, y0, x1, y1 = box
    for size in range(28, 17, -1):
        font = ImageFont.load_default(size=size)
        measured = draw.textbbox((0, 0), value, font=font)
        if measured[2] - measured[0] <= x1-x0-2 and measured[3] - measured[1] <= y1-y0-2:
            draw.text((x0+1-measured[0], y0+1-measured[1]), value, font=font, fill="black")
            return
    raise ConstructionError("REPLACEMENT_DOES_NOT_FIT_LEGIBLY")


def construct(path, context: EvidenceContext, output_dir, operator, edited, replacements, relations, parameters):
    parameters = {**parameters, "construction_version": "phase4.v1", "pillow_version": PILLOW_VERSION,
                  "padding_pixels": 4, "minimum_replacement_font_size": 18}
    test_id = digest(canonical({"source": context.original_sha256, "operator": operator,
                                "edited": sorted(edited), "parameters": parameters,
                                "evidence": context.model_dump(mode="json"),
                                "relations": [asdict(r) for r in relations]}))[:24]
    common = {"test_id": test_id, "operator": operator, "original_sha256": context.original_sha256,
              "evidence_mode": context.mode, "parameters": parameters}
    try:
        original, image = source_guard(path, context)
        require_fields(context, edited)
        boxes = selected_boxes(image, context, edited)
    except (ConstructionError, OSError, ValueError) as exc:
        return TransformResult(**common, validity="ineligible", reason=str(exc))
    output_dir = Path(output_dir).resolve()
    source_path = Path(path).resolve()
    destination = output_dir / (test_id + ".png")
    if destination == source_path or output_dir == source_path.parent:
        return TransformResult(**common, validity="ineligible", reason="OUTPUT_MUST_BE_SEPARATE_FROM_SOURCE_DIRECTORY")
    edited_image = image.copy()
    mask = Image.new("L", image.size, 0)
    draw, mask_draw = ImageDraw.Draw(edited_image), ImageDraw.Draw(mask)
    try:
        for name, box in boxes:
            exclusive = (box[0], box[1], box[2]-1, box[3]-1)
            draw.rectangle(exclusive, fill="white")
            mask_draw.rectangle(exclusive, fill=255)
            if name.value in replacements:
                render_replacement(draw, replacements[name.value], box)
        difference = ImageChops.difference(image, edited_image)
        if difference.getbbox() is None:
            raise ConstructionError("NO_PIXEL_CHANGE")
        outside = ImageChops.invert(mask)
        if any(ImageChops.multiply(channel, outside).getbbox() is not None for channel in difference.split()):
            raise ConstructionError("PIXELS_CHANGED_OUTSIDE_EDIT_MASK")
        if Path(path).read_bytes() != original:
            raise ConstructionError("SOURCE_CHANGED_DURING_CONSTRUCTION")
    except (ConstructionError, OSError) as exc:
        return TransformResult(**common, validity="invalid", reason=str(exc))
    data = io.BytesIO()
    edited_image.save(data, format="PNG")
    mask_data = io.BytesIO()
    mask.save(mask_data, format="PNG")
    mask_path = output_dir / (test_id + ".mask.png")
    if destination.exists() and destination.read_bytes() != data.getvalue():
        return TransformResult(**common, validity="invalid", reason="TEST_COPY_COLLISION")
    if mask_path.exists() and mask_path.read_bytes() != mask_data.getvalue():
        return TransformResult(**common, validity="invalid", reason="EDIT_MASK_COLLISION")
    result = TransformResult(**common, validity="valid", reason="SOURCE_IMMUTABLE_PIXELS_CHANGED_ONLY_WITHIN_VERIFIED_MASK",
                             transformed_sha256=digest(data.getvalue()), transformed_path=str(destination), mask_path=str(mask_path),
                             mask_sha256=digest(mask_data.getvalue()),
                             changed_fields=tuple(sorted(name.value for name in edited)), relations=tuple(relations),
                             boxes=tuple(box for _, box in boxes))
    audit_path = output_dir / (test_id + ".json")
    if audit_path.exists():
        try:
            if canonical(json.loads(audit_path.read_text(encoding="utf-8"))) != canonical(result.to_dict()):
                raise ValueError("different audit")
        except (OSError, ValueError):
            return TransformResult(**common, validity="invalid", reason="TEST_AUDIT_COLLISION")
    output_dir.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        destination.write_bytes(data.getvalue())
    if not mask_path.exists():
        mask_path.write_bytes(mask_data.getvalue())
    if not audit_path.exists():
        write_json(audit_path, result.to_dict())
    return result


def ineligible(operator, context, reason, parameters=None):
    parameters = parameters or {}
    test_id = digest(canonical([operator, context.original_sha256, reason, parameters]))[:24]
    return TransformResult(test_id, operator, "ineligible", reason, context.original_sha256,
                           context.mode, parameters=parameters)
