# Phase 4 — Counterfactual test operators

**G4 construction gate: Passed.** ValueSwap, EvidenceDrop and DistractorShift are
implemented with repeatable, audited edits and a separate relation oracle.
The CPU suite passes 194 tests. Development-only construction diagnostics yield
52 valid candidates and eight ineligible candidates across twenty original
invoices. No new Patram calls were made; model relation outcomes remain unmeasured.

## Operator behavior

| Operator | Edit and expected relations | Dependency guard |
| --- | --- | --- |
| ValueSwap | Replace every localized occurrence of selected values; expect replacements and validated unrelated baseline invariants | The edited set must include its entire dependency component. Numeric replacements must satisfy the declared product, percentage and sum equations using Decimal and INR 0.01 rounding. |
| EvidenceDrop | Erase all direct occurrences in the target's dependency component; expect explicit native nulls for those fields and unrelated invariants | Removing only total is insufficient when quantity, rate and tax can reconstruct it. Repeated totals and all six connected numeric fields are removed together. |
| DistractorShift | Change an independent source field; expect the supported target to stay equal to its original baseline, and edited fields to match replacements | Shared target dependencies, unsupported targets and incomplete target localization are ineligible. The demonstrated supplier edit is independent of the numeric total. |

For the shared numeric example, quantity 19 and unit rate 1.23 give subtotal
23.37; tax rate 19% gives rounded tax 4.44 and total 27.81. All six numeric fields
change in one test image, with three unrelated invariants. Single-field total
swaps and inconsistent equations are rejected.

## Evidence and edit requirements

`src/evidence.py` defines an explicit `EvidenceContext`: source hash and dimensions,
field answerability, validated complete occurrence regions, protected regions,
declared dependency equations/edges, and witnesses for dependency completeness
and the edit surface. Unknown localization, incomplete inventories, ambiguous or
illegible edited values, missing witnesses and unsafe surfaces skip the test.
Runtime mode rejects generator-derived `synthetic_diagnostic` regions.

There is no automatic runtime localizer in this phase. A caller must provide
independently validated runtime evidence before these operators can run on an
unseen upload. Without it, the operators skip. The diagnostic adapter is confined
to `scripts/operator_diagnostics.py`, rejects non-development annotations and
explicitly labels every result `metadata_assisted_diagnostic`. Source truth values
are not carried into the evidence context; invariant answers come from the actual
Phase 3 baseline. Calibration and held-out pages are not edited or inferred.

Each edit uses a separate test copy and binary mask. Guards check source SHA,
image bounds and format, protected labels/distractors, nonedited values, box
overlap, white-background corners and readable replacement fit. The constructor
checks unchanged pixels outside the mask and unchanged original bytes, then
records source/test/mask hashes, boxes, parameters and expected relations. IDs bind
the source, evidence, edit, relations and construction version. Repeating an edit
reuses identical artifacts; conflicting image, mask or audit files are preserved
and rejected. Tiny replacement fonts are prohibited.

`ineligible` means required evidence or preconditions are missing. `invalid` means
construction or its integrity checks failed. Neither is a failed model relation.
Scan variants are intentionally skipped until their surfaces can be validated.
The checks do not independently prove a caller's asserted occurrence completeness;
this remains an evidence-provider responsibility.

## Relation oracle

`src/oracle.py` independently validates normalized invoice structure and requires
an inference-record reference before scoring. IDs and normalized dates use exact
equality; numeric fields use Decimal equality. An explicit finite nonnegative
money-only tolerance is supported, defaults to zero, and does not relax quantity
or tax-rate comparisons. EvidenceDrop requires an actual native null, rather than
a parser-created null or a field with normalization errors.

The oracle preserves actual expected/observed values and numeric deltas in its
own outcome record. It does not rewrite tolerant observations to fit the older
exact-string audit contract. Missing inference, parse failures and invalid edits
are recorded as not evaluated. Relation agreement does not prove that the
original answer was correct and never corrects or releases a value.

## Reproduce the construction diagnostic

From the repository root, with the previously imported Phase 3 evidence present:

```powershell
python -m scripts.operator_diagnostics --baseline-jsonl results/phase3-colab-import/999c6b59989e500b/run/dev_baseline.jsonl
python -m pytest -q
```

The script verifies the frozen dataset before and after edits. It writes copies,
masks, per-test audits, `construction_manifest.jsonl` and
`construction_report.json` under the ignored `results/phase4-operators/` directory.
It also writes the labelled [operator preview](phase4-operators-preview.png).
The tracked [validation receipt](PHASE4_VALIDATION.json) records counts and source
digests. No GPU, HF token or model load is needed.

| Operator | Valid | Ineligible |
| --- | ---: | ---: |
| ValueSwap | 18 | 2 |
| EvidenceDrop | 18 | 2 |
| DistractorShift | 16 | 4 |
| Total | 52 | 8 |

Six skips are unverified scan surfaces; two are absent supplier replacement
sources. The separate shared numeric example is valid and is not counted among
the sixty candidates. The original dataset hash remains
`2092e58bda2b3b767c20d2ce437abecef2c68bbdcfd8961674b2709329a8ebdd`.

CPU tests cover positive edits, dependency conflicts, duplicate removal, absent
and unknown evidence, region bounds/overlap, immutable pixels/source bytes,
repeatability and collision refusal, invalid rendering, exact/tolerant comparison,
native-null separation and genuine disagreement detection using labelled unit
fixtures. These fixtures are not saved model evidence.

## Next boundary

Phase 5 still needs candidate scheduling, budget enforcement, shared actual
follow-up inference, provenance binding from each image to its response, and a
real development pilot. Runtime localization, calibrated release decisions and
held-out reliability gains are not established by G4. External public-data
permissions and final evaluation freeze remain pending.
