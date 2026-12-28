"""Generate the immutable family-isolated MorphBench-India synthetic dataset."""

import argparse
import json
from pathlib import Path

from src.dataset import COUNTS, LAYOUTS, VERSION, family_assignments, generator_identity, render_document
from src.phase1 import canonical, digest, write_json


def generate(output, seed=20261225, counts=None):
    output = Path(output)
    counts = dict(COUNTS if counts is None else counts)
    identity = {"name": "MorphBench-India", "version": VERSION, "seed": seed, "counts": counts,
                "family_assignments": family_assignments(), "generator": generator_identity()}
    if output.exists() and any(output.iterdir()):
        from scripts.validate_dataset import validate_dataset
        manifest = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
        if manifest["specification"] != identity:
            raise ValueError("Frozen dataset differs from requested generation; choose a new output directory")
        return validate_dataset(output)
    if set(counts) != set(COUNTS):
        raise ValueError("Specify exactly development, calibration and held_out counts")
    for split, count in counts.items():
        n = sum(layout.split == split for layout in LAYOUTS)
        if type(count) is not int or count < n:
            raise ValueError("Each split needs at least one page per assigned family")
    output.mkdir(parents=True, exist_ok=True)
    for split, count in counts.items():
        families = [layout for layout in LAYOUTS if layout.split == split]
        inputs, truths = [], []
        for position in range(count):
            layout = families[position % len(families)]
            image, annotation = render_document(layout, seed, position // len(families))
            name = f"runtime/{split}/images/{annotation['document_id']}.png"
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(image)
            sha = digest(image)
            inputs.append({"document_id": annotation["document_id"], "image_path": name, "sha256": sha})
            truths.append({**annotation, "image_path": name, "sha256": sha})
        for name, records in ((f"runtime/{split}/inputs.jsonl", inputs), (f"evaluation/{split}/truth.jsonl", truths)):
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(json.dumps(record, sort_keys=True) + "\n" for record in records), encoding="utf-8")
    write_json(output / "evaluation/provenance.json", {
        "source": "original synthetic rendering", "license": "Apache-2.0",
        "external_documents": 0, "contains_real_personal_records": False,
        "external_check_status": "deferred_not_claimed", "font": "Pillow bundled default scalable font",
        "language_limit": "Latin-script English and transliterated Hindi only; no Devanagari coverage claimed",
    })
    (output / "LICENSE.txt").write_text(Path("LICENSE").read_text(encoding="utf-8"), encoding="utf-8")
    (output / "README.md").write_text(
        "# MorphBench-India v1 synthetic invoices\n\n"
        "Original fictional documents under Apache-2.0. No model predictions.\n"
        "Only runtime/ images and inputs.jsonl belong in the reading pipeline.\n"
        "evaluation/ contains labels, regions, template families and dependencies; do not pass it to the reader.\n"
        "Splits are assigned by template family before rendering. Counterfactual derivatives must follow the parent split.\n"
        "Truth covers explicitly stated fields only. Absent direct values may still be derivable; null labels alone do not justify an EvidenceDrop oracle.\n"
        "English and Latin-transliterated Hindi only. No Devanagari coverage or held-out model performance is claimed.\n"
        "freeze.json records source file hashes and the deterministic generation identity. Do not modify frozen originals.\n",
        encoding="utf-8",
    )
    files = {path.relative_to(output).as_posix(): digest(path.read_bytes())
             for path in sorted(output.rglob("*")) if path.is_file()}
    frozen = {"specification": identity, "files": files}
    write_json(output / "freeze.json", {**frozen, "dataset_sha256": digest(canonical(frozen))})
    from scripts.validate_dataset import validate_dataset
    return validate_dataset(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/generated/morphbench-india-v1"))
    parser.add_argument("--seed", type=int, default=20261225)
    args = parser.parse_args()
    print(json.dumps(generate(args.output, args.seed), indent=2))


if __name__ == "__main__":
    main()
