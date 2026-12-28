# Phase 2 — frozen synthetic invoices

Generated and validated **100 single-page, single-line-item synthetic invoices**
using seed `20261225`. No Patram/model calls, prediction-driven filtering or
threshold tuning were performed. This completes the requested synthetic-data
foundation. The proposed external public-document check is still pending.

Dataset SHA-256:
`2092e58bda2b3b767c20d2ce437abecef2c68bbdcfd8961674b2709329a8ebdd`.
The tracked `configs/morphbench-india-v1.freeze.json` is an exact copy of the
generated freeze manifest. `docs/PHASE2_VALIDATION.json` records the checks.

## Family split

Each family has ten pages, one for every variation profile. The split is fixed
before rendering; seed changes do not move families between splits.

| Split | Pages | Exclusive families |
| --- | --- | --- |
| Development | 20 | stacked_ledger, classic_items |
| Calibration | 30 | supplier_sidebar, narrow_receipt, landscape_register |
| Held-out | 50 | split_panels, footer_summary, boxed_nine_grid, summary_left, commercial_blocks |

Layouts differ in geometry and field organization, including a landscape form,
receipt, sidebar, nine-cell grid, left summary and footer summary. They share
the canonical nine-field task and synthetic rendering components. This is
template-family isolation within our generator, not proof of generalization to
unfamiliar real invoice issuers.

## Variation and label policy

The ten profiles are complete, Indian digit grouping, textual date, absent tax,
ambiguous date, absent supplier, mild grayscale/blur/JPEG scan, unrelated invoice/
order distractors, repeated total, and explicit zero amounts. Across the set,
there are 850 supported fields, 40 directly absent fields and ten ambiguous dates.
There are 900 field labels and 870 nonempty value regions; repeated totals have
two regions, and an ambiguous visible date has a region despite null normalized
truth. Empty source cells have no value region.

Money uses Decimal and declared half-up rounding to 0.01 INR. Dates are ISO or
unambiguous English textual dates; `03/04/2026` is deliberately ambiguous and
therefore normalized truth is null. Zero is a supported value, never null.

Source pages explicitly state their one-item arithmetic and absence of other
charges. The evaluation task extracts **stated values only**. A directly absent
field may still be derivable from that arithmetic; it is labelled absent-direct
for extraction, not certified unanswerable. Dependencies and the removal guard
make this explicit. An EvidenceDrop test must remove all repeated and derivable
evidence before expecting null. Null labels alone never establish eligibility.

Three families use English plus Latin-transliterated Hindi labels such as
Vikreta, Matra and Kul. No Devanagari or broad multilingual coverage is claimed.
The scan profile is mild and representative pages remain readable; there are
no intentionally illegible cases in this release. General typography diversity
is limited to the bundled scalable font at different sizes and wrapping.

## Runtime boundary and files

```text
data/generated/morphbench-india-v1/
  runtime/
    development/inputs.jsonl
    development/images/*.png
    calibration/inputs.jsonl
    calibration/images/*.png
    held_out/inputs.jsonl
    held_out/images/*.png
  evaluation/
    development/truth.jsonl
    calibration/truth.jsonl
    held_out/truth.jsonl
    provenance.json
  freeze.json
  LICENSE.txt
  README.md
```

Runtime rows contain exactly `document_id`, `image_path`, `sha256`. Document IDs
are opaque, deterministic identifiers. Truth, original displayed strings,
answerability, regions, label rectangles, family IDs, dependencies, distractor
roles and generation seed are evaluation-only. Regions use source pixel
coordinates `(x0, y0, x1, y1)`, exclusive end coordinates. They describe the final
image, including the mild scan variant; no spatial rotation is used.

The full ZIP contains this entire tree and is about 6.14 MB. The runtime-only
ZIP contains only the `runtime/` tree and is about 6.10 MB; it excludes truth,
source boxes and dependency metadata. Both include separate split directories.
Use only development inputs during the baseline/development stage. Do not run
or tune against held-out labels before the planned final evaluation freeze.

## Reproduction and validation

From the repository root, using Python 3.11–3.13:

```powershell
python -m pip install -r requirements-data.txt
python -m scripts.generate
python -m scripts.validate_dataset --report docs/PHASE2_VALIDATION.json
python -m scripts.preview_dataset
python -m scripts.package_dataset
```

The default output is `data/generated/morphbench-india-v1`. Repeating the same
generation request validates and reuses an intact frozen dataset. Different
seed/counts/source identity require a new output directory; there is no force
overwrite option. Hashes cover all source images, runtime indexes, annotations,
provenance, README and license. The freeze hash also covers the family assignment,
seed, counts, generator source hashes and Pillow version. Use pinned Pillow 12.0.0;
different renderer versions may produce different pixels and hashes.

The validator checks exact file hashes, counts, unique IDs/image bytes, family
isolation, parent/derivative split and family inheritance, schema validity,
displayed-to-normalized values, arithmetic, answerability, dependency graph,
label/value rectangle bounds, non-overlapping value evidence, repeated regions
and a runtime index free of truth metadata. All 100 pages pass.

Visual QA covered the ten-family contact sheet and four full-resolution cases:
Indian grouping in classic_items, mild scan in landscape_register, ambiguous
date in boxed_nine_grid, and repeated total in commercial_blocks. No clipping or
unreadable principal fields were observed in those reviewed pages; this is not
a claim of manual inspection of every page.

Full CPU suite: **128 passed**, including 22 dataset tests. Tests demonstrate
repeatable output, rejection of changed frozen bytes, family/lineage leakage,
wrong labels/boxes/dependencies and runtime metadata contamination. The existing
Phase 1 source fingerprint is unchanged, so the verified Colab evidence remains valid.

## External data decision and phase boundary

Task 2.4's proposed twenty public pages are not included. This request specifically
generates the controlled nine-field synthetic invoices. No licensed, task-compatible
external mapping has been verified in this phase, and public receipts may not
expose the same field set. The custom synthetic data is a justified foundation
for controlled operator testing, not a substitute claim of real-world evaluation.
Retain the external target as pending and resolve permissions/mapping before
final evaluation, or record an explicit final justified alternative then.

The synthetic data gate is passed. Full Phase 2 still records the external-data
item as pending. `configs/eval.yaml` now freezes only the synthetic family split;
the overall evaluation remains blocked on external permissions, development
timing, budget choice and calibration/freeze. Stop here; no Phase 3 inference has
been launched on the dataset.
