"""Development-only, explicitly metadata-assisted construction diagnostics. No model calls."""

import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from src.evidence import ArithmeticRelation, EvidenceContext, FieldEvidence
from src.operators import distractor, evidence_drop, value_swap
from src.oracle import evaluate
from src.phase1 import digest, write_json
from src.schema import FieldId, Region


def synthetic_context(annotation):
    """Diagnostic adapter only. Never call this with runtime mode or held-out labels."""
    if annotation["split"] != "development":
        raise ValueError("Phase 4 construction diagnostics are development-only")

    def region(box):
        return Region(x0=box[0], y0=box[1], x1=box[2], y1=box[3], source="synthetic_diagnostic")

    fields = {FieldId(name): FieldEvidence(
        regions=[region(box) for box in annotation["regions"][name]],
        answerability=annotation["answerability"][name], validated=True, complete=True,
        validation_note="Renderer's complete value-region inventory; metadata-assisted diagnostic only",
    ) for name in annotation["truth"]}
    protected = [region(box) for box in annotation["label_regions"].values()]
    protected += [region(item["box"]) for item in annotation["distractors"]]
    return EvidenceContext(
        original_sha256=annotation["sha256"], image_size=tuple(annotation["image_size"]),
        mode="metadata_assisted_diagnostic", fields=fields, protected_regions=protected,
        equations=[ArithmeticRelation.model_validate(item) for item in annotation["relations"]],
        dependency_graph_complete=True,
        dependency_note="Generator's declared one-item relationships; all direct duplicates enumerated; labels are diagnostic only",
        edit_surface_verified=annotation["capture"] == "clean_render",
        surface_note="Known white renderer background; scan variants intentionally ineligible",
    )


def make_preview(source_path, results, output):
    sheet = Image.new("RGB", (1600, 650), "#e8edf1")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=18)
    views = [("ORIGINAL (immutable)", source_path)] + [
        (result.operator.upper() + " - TEST COPY", Path(result.transformed_path)) for result in results
    ]
    for i, (label, path) in enumerate(views):
        with Image.open(path) as image:
            preview = ImageOps.contain(image.convert("RGB"), (370, 540))
        x = i * 400 + 15
        sheet.paste(preview, (x + (370-preview.width)//2, 55))
        draw.text((x, 15), label, font=font, fill="#162b41")
    draw.text((15, 615), "Metadata-assisted construction preview only. No Patram follow-up has been run.", font=font, fill="#162b41")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)


def run_diagnostics(dataset_root, baseline_jsonl, output_dir, preview_path=None):
    root, output = Path(dataset_root), Path(output_dir)
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("Diagnostic copies must be outside the frozen dataset tree")
    from scripts.validate_dataset import validate_dataset
    before = validate_dataset(root)
    annotations = [json.loads(line) for line in (root / "evaluation/development/truth.jsonl").read_text().splitlines()]
    baselines = {row["document_id"]: row for row in map(json.loads, Path(baseline_jsonl).read_text().splitlines())}
    if set(baselines) != {annotation["document_id"] for annotation in annotations}:
        raise ValueError("Need the exact twenty genuine development baseline records")
    entries, preview_results, numeric_example = [], {}, None
    for index, annotation in enumerate(annotations):
        record = baselines[annotation["document_id"]]
        if (record.get("origin") != "live_patram" or record["original_sha256"] != annotation["sha256"]
                or record["parsed"]["normalized"] is None):
            raise ValueError("Baseline source/provenance/parse mismatch")
        baseline = record["parsed"]["normalized"]
        source_path = root / annotation["image_path"]
        context = synthetic_context(annotation)
        results = [
            value_swap.apply(source_path, context, baseline, {"invoice_number": f"VS-{index:08}"}, output / "copies"),
            evidence_drop.apply(source_path, context, baseline, "total", output / "copies"),
            distractor.apply(source_path, context, baseline, "total", {"supplier": "Nila Supply"}, output / "copies"),
        ]
        if all(result.validity == "valid" for result in results) and not preview_results:
            preview_results = {"source": source_path, "results": results}
        for result in results:
            entries.append({"parent_document_id": annotation["document_id"], "split": "development",
                            "template_family": annotation["template_family"], "baseline_record_id": record["record_id"],
                            **result.to_dict(), "oracle": evaluate(result, {}, inference_record_id=None)})
        if numeric_example is None and annotation["profile"] == "complete":
            numeric_example = value_swap.apply(source_path, context, baseline, {
                "quantity": "19", "unit_rate": "1.23", "subtotal": "23.37", "tax_rate": "19",
                "tax_amount": "4.44", "total": "27.81",
            }, output / "numeric-example")
    after = validate_dataset(root)
    if after["dataset_sha256"] != before["dataset_sha256"]:
        raise ValueError("Original frozen dataset changed")
    output.mkdir(parents=True, exist_ok=True)
    (output / "construction_manifest.jsonl").write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    report = {"phase": 4, "scope": "metadata_assisted_development_construction_only",
              "parent_documents": len(annotations), "candidate_tests": len(entries),
              "counts": dict(Counter(entry["validity"] for entry in entries)),
              "per_operator": {operator: dict(Counter(entry["validity"] for entry in entries if entry["operator"] == operator))
                               for operator in ("value_swap", "evidence_drop", "distractor_shift")},
              "skip_reasons": dict(Counter(entry["reason"] for entry in entries if entry["validity"] == "ineligible")),
              "source_dataset_sha256": before["dataset_sha256"], "source_unchanged": True,
              "followup_inferences": 0, "model_relation_pass_rate": None,
              "numeric_shared_example": numeric_example.to_dict() if numeric_example else None}
    write_json(output / "construction_report.json", report)
    if preview_path and preview_results:
        make_preview(preview_results["source"], preview_results["results"], preview_path)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, default=Path("data/generated/morphbench-india-v1"))
    parser.add_argument("--baseline-jsonl", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("results/phase4-operators"))
    parser.add_argument("--preview", type=Path, default=Path("docs/phase4-operators-preview.png"))
    args = parser.parse_args()
    print(json.dumps(run_diagnostics(args.dataset_root, args.baseline_jsonl, args.output_dir, args.preview), indent=2))


if __name__ == "__main__":
    main()
