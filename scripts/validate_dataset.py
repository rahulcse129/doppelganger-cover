"""Validate a frozen synthetic dataset without exposing labels to a model."""

import argparse
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

from PIL import Image

from src.dataset import FIELDS, LAYOUTS, PROFILES, RELATIONS, VERSION
from src.phase1 import canonical, digest
from src.schema import Invoice


def require(condition, message):
    if not condition:
        raise ValueError(message)


def overlaps(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def normalized_display(field, value):
    if value is None:
        return None
    if field in {"supplier", "invoice_number"}:
        return value
    if field == "invoice_date":
        if "/" in value:
            return None  # The generator's sole slash-format case is ambiguous.
        if " " in value:
            day, month, year = value.split()
            months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
            return date(int(year), months.index(month) + 1, int(day))
        return date.fromisoformat(value)
    return Decimal(value.removeprefix("INR ").removeprefix("Rs. ").replace(",", "").removesuffix("%"))


def validate_dataset(root):
    root = Path(root).resolve()
    frozen = json.loads((root / "freeze.json").read_text(encoding="utf-8"))
    content = {"specification": frozen["specification"], "files": frozen["files"]}
    require(digest(canonical(content)) == frozen["dataset_sha256"], "Dataset manifest hash mismatch")
    actual_paths = {p.relative_to(root).as_posix() for p in root.rglob("*")
                    if p.is_file() and p.name not in {"freeze.json", "validation.json"}}
    require(actual_paths == set(frozen["files"]), "Files added to or missing from frozen source tree")
    for name, sha in frozen["files"].items():
        path = (root / name).resolve()
        require(path.is_relative_to(root), "Unsafe manifest path")
        require(digest(path.read_bytes()) == sha, f"Frozen file checksum mismatch: {name}")
    spec = frozen["specification"]
    require(spec["version"] == VERSION, "Unknown dataset version")
    assignments = spec["family_assignments"]
    require(assignments == {layout.family: layout.split for layout in LAYOUTS}, "Unexpected family assignment")
    require(len({(layout.size, layout.cells) for layout in LAYOUTS}) == len(LAYOUTS), "Duplicate layout geometry")
    records, hashes, ids = [], set(), set()
    counts, families, profile_counts, answerability = Counter(), Counter(), Counter(), Counter()
    all_boxes = 0
    for split, expected_count in spec["counts"].items():
        inputs = jsonl(root / f"runtime/{split}/inputs.jsonl")
        labels = jsonl(root / f"evaluation/{split}/truth.jsonl")
        require(len(inputs) == len(labels) == expected_count, f"Split count mismatch: {split}")
        by_id = {row["document_id"]: row for row in labels}
        require(len(by_id) == len(labels), "Duplicate document label ID")
        for row in inputs:
            require(set(row) == {"document_id", "image_path", "sha256"}, "Evaluation metadata leaked into runtime index")
            require(row["document_id"] not in ids, "Duplicate document ID across splits")
            require(row["sha256"] not in hashes, "Duplicate source image across dataset")
            ids.add(row["document_id"])
            hashes.add(row["sha256"])
            record = by_id[row["document_id"]]
            records.append(record)
            require(record["split"] == split == assignments[record["template_family"]], "Template family leakage")
            require(record["image_path"] == row["image_path"] and record["sha256"] == row["sha256"], "Runtime/label identity mismatch")
            require(row["image_path"].startswith(f"runtime/{split}/images/"), "Source image outside its split")
            with Image.open(root / row["image_path"]) as image:
                require(image.format == "PNG" and list(image.size) == record["image_size"], "Invalid image dimensions/format")
            truth = Invoice.model_validate(record["truth"]).model_dump()
            require(set(record["regions"]) == set(record["answerability"]) == set(FIELDS), "Incomplete annotation schema")
            require(record["relations"] == list(RELATIONS), "Unexpected dependency relations")
            require(record["minimum_value_font_size"] >= 18, "Value font below minimum readable size")
            field_boxes = []
            for field in FIELDS:
                expected_dependencies = sorted({other for relation in RELATIONS if field in relation["fields"]
                                                for other in relation["fields"] if other != field})
                require(record["dependencies"].get(field) == expected_dependencies, "Incorrect dependency graph")
                label_box = record["label_regions"][field]
                w, h = record["image_size"]
                require(len(label_box) == 4 and 0 <= label_box[0] < label_box[2] <= w
                        and 0 <= label_box[1] < label_box[3] <= h, "Label region outside image bounds")
                value, displayed = truth[field], record["displayed_values"][field]
                require(normalized_display(field, displayed) == value, f"Displayed value disagrees with canonical truth: {field}")
                state = record["answerability"][field]
                expected_state = "ambiguous" if field == "invoice_date" and displayed == "03/04/2026" else "absent" if value is None else "supported"
                require(state == expected_state, "Incorrect answerability annotation")
                require(bool(record["regions"][field]) == (displayed is not None), "Missing/spurious source region")
                for box in record["regions"][field]:
                    w, h = record["image_size"]
                    require(len(box) == 4 and 0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h,
                            "Source region outside image bounds")
                    require(all(not overlaps(box, previous) for previous in field_boxes), "Overlapping value evidence boxes")
                    field_boxes.append(box)
                    all_boxes += 1
                answerability[state] += 1
            if record["profile"] == "repeated_total":
                require(len(record["regions"]["total"]) == 2, "Repeated total lacks both evidence regions")
            for relation in RELATIONS:
                fields = relation["fields"]
                if any(truth[field] is None for field in fields):
                    continue
                a, b, result = [Decimal(truth[field]) for field in fields]
                expected = a * b if relation["kind"] == "product" else a * b / 100 if relation["kind"] == "percentage" else a + b
                require(expected.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == result, "Incorrect explicit arithmetic label")
            counts[split] += 1
            families[record["template_family"]] += 1
            profile_counts[record["profile"]] += 1
    by_id = {record["document_id"]: record for record in records}
    for record in records:
        parent = record["parent_document_id"]
        if parent is not None:
            require(parent in by_id and by_id[parent]["split"] == record["split"]
                    and by_id[parent]["template_family"] == record["template_family"], "Parent/derivative split leakage")
    runtime_files = [p for p in root.rglob("runtime/**/*") if p.is_file()]
    require(all(p.suffix == ".png" or p.name == "inputs.jsonl" for p in runtime_files), "Unexpected file in runtime tree")
    return {"status": "passed", "dataset": "MorphBench-India", "dataset_sha256": frozen["dataset_sha256"],
            "counts": dict(counts), "total_documents": len(records), "evaluated_fields": len(records) * 9,
            "families": dict(families), "profiles": dict(profile_counts), "answerability": dict(answerability),
            "value_regions": all_boxes, "duplicate_images": 0, "family_leakage": False,
            "runtime_contains_truth": False, "external_documents": 0, "inference_performed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/generated/morphbench-india-v1"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = validate_dataset(args.dataset)
    if args.report:
        from src.phase1 import write_json
        write_json(args.report, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
