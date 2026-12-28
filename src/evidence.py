"""Explicit localization/dependency evidence. No dataset or truth loading here."""

from typing import Literal

from pydantic import Field, model_validator

from src.schema import Answerability, Contract, FieldId, Nonempty, Region, Sha256


class FieldEvidence(Contract):
    regions: list[Region]
    answerability: Answerability = Answerability.UNKNOWN
    validated: bool = False
    complete: bool = False
    validation_note: str = ""


class ArithmeticRelation(Contract):
    kind: Literal["product", "percentage", "sum"]
    fields: tuple[FieldId, FieldId, FieldId]


class EvidenceContext(Contract):
    original_sha256: Sha256
    image_size: tuple[int, int]
    mode: Literal["runtime", "metadata_assisted_diagnostic"]
    fields: dict[FieldId, FieldEvidence]
    protected_regions: list[Region] = Field(default_factory=list)
    equations: list[ArithmeticRelation] = Field(default_factory=list)
    extra_dependencies: list[tuple[FieldId, FieldId]] = Field(default_factory=list)
    dependency_graph_complete: bool = False
    dependency_note: str = ""
    edit_surface_verified: bool = False
    surface_note: str = ""
    money_quantum: Literal["0.01"] = "0.01"

    @model_validator(mode="after")
    def enforce_boundary(self):
        if set(self.fields) != set(FieldId):
            raise ValueError("Evidence must explicitly describe all nine fields, including unknowns")
        regions = [r for item in self.fields.values() for r in item.regions] + self.protected_regions
        if self.mode == "runtime" and any(r.source == "synthetic_diagnostic" for r in regions):
            raise ValueError("Synthetic gold regions cannot be used as runtime evidence")
        if any(size <= 0 for size in self.image_size):
            raise ValueError("Image dimensions must be positive")
        return self

    def closure(self, selected):
        selected = set(selected)
        changed = True
        while changed:
            before = set(selected)
            for relation in self.equations:
                if selected.intersection(relation.fields):
                    selected.update(relation.fields)
            for a, b in self.extra_dependencies:
                if a in selected or b in selected:
                    selected.update((a, b))
            changed = before != selected
        return selected


def rectangle(region):
    return (region.x0, region.y0, region.x1, region.y1)


def intersects(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])
