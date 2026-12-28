# Phase 7 — Frozen held-out Colab evaluation

**Collection setup ready; G7 pending actual held-out outputs and review.** The
Phase 6 threshold (0.25), one-follow-up/50s cap, original extraction prompt,
reader, heuristic and release policy are unchanged. The new orchestration uses
only additive comparison code. `configs/phase7.protocol.json` locks its hashes,
self-check instruction, deterministic orders and held-out manifest before any
real held-out response is generated. The Phase 6 freeze remains verifiable.
All **259 CPU tests pass**, including twelve new final-run tests. Invented unit
responses and figures are confined to temporary test storage.

## Run in Colab

1. Upload [phase7_colab.ipynb](../notebooks/phase7_colab.ipynb).
2. Select **T4**, use the same Python 3.13 environment as calibration and enable
   the existing `HF_TOKEN` secret for this notebook.
3. Run its **seven numbered cells individually**. Cell 3 checks frozen files and
   all input hashes without a model; cell 5 collects actual outputs. It prints
   per-document stages and checkpoints each read. Cell 6 verifies zero-call replay.
4. Return `phase7-heldout-evidence.zip` from cell 7. Export partial evidence if a
   worker or session stops. Keep journals, reservations, locks and raw records.

Allow about **three hours plus loading**. Full comparison collection expects
roughly 231 reads initially, with an upper bound of 251: fifty baselines, up to
three distinct test images and one self-check per document, plus one warm-up.
Eligibility skips reduce this. New loads add separately recorded warm-ups. This
is longer than calibration because exhaustive/self-check references require real
extra calls. No paid resources are purchased. Model/runtime identity must match
the calibration receipt; it cannot be relaxed after seeing final outputs.

The project is `/content/doppelganger-cover-phase7`, with an independent Drive
folder `MyDrive/DoppelgangerCOVER/phase7-heldout-v1`. Existing complete calls are
reused. A reserved call with no saved output blocks automatic retry. Concurrent
workers cannot spend the same run budget. Do not delete evidence to resume or
change policies, remove difficult pages or choose new thresholds from this run.

## Scope and data isolation

The notebook contains fifty frozen held-out images from five distinct families.
It contains no truth-value files, calibration images or development images.
Packaging projects the annotation records into **generator-derived evidence
regions, answerability and dependency metadata**, excluding truth/displayed values.
Those metadata are explicitly labelled diagnostic and are not an inferred runtime
localizer. Collection and method decision code never load held-out truth values.
Scoring opens the fixed labels locally only after provenance and replay checks.

This is the metadata-assisted synthetic scope approved at Phase 6. Its known
answerability guards can withhold errors without a failed transformation. Scores
must not be presented as automatic runtime reliability or external-data results.

## Comparisons and cost

| Method | Decision/input behavior | Follow-up cost |
| --- | --- | --- |
| Vanilla | Release original non-null normalized reader values without verification | None |
| Self-check | One image/schema reread reviewing the unverified previous response; release its own normalized non-null values | One separate prompt/read; cost reported separately |
| Fixed order | ValueSwap, EvidenceDrop, DistractorShift, skipping invalid/ineligible candidates | Same one-read/50s admission cap as COVER |
| Random | Sort candidate image groups by test ID, then shuffle with frozen seed plus source-hash-derived integer | Same cap and pool as COVER |
| COVER | Frozen utility/cost scheduler and calibrated release policy | Frozen one-read/50s admission cap |
| Exhaustive | All eligible distinct image groups, same calibrated release policy | Full actual reference cost; outside matched cap |

Original baseline reads are outside follow-up caps. The exhaustive collector
acquires each eligible response once, while each comparison chooses its inputs
without seeing their content and queries only selected records. Identical
image/prompt/model reads are shared, not billed again for each field/method.
Per-method historical costs describe a method run; summing them is not the
physical collection cost. Physical cost uses the union of unique actual records,
with loading/warm-up disclosed separately. Measured time is reader wall time,
not GPU-kernel-only time. Actual overruns are retained and stop capped methods.

The no-test selective ablation is included and cannot accept without a passing
test. No-adaptive-priority equals COVER when the frozen maximum is one test.
The optional per-field ablation is not run: measured repeated per-field reads
cannot be invented from a shared cache.

Self-check changes the reader output rather than preserving the original.
Its exact-match/coverage/risk use that revised output. Original-answer flagging
recall and false rejection are not directly comparable and are reported undefined
for self-check. All methods retain the same fifty-document/nine-field denominator;
errors/native nulls remain in the evidence and metrics.

## Reproduction and review

```powershell
python -m scripts.freeze_evaluation --verify
python -m scripts.build_final_colab
python -m scripts.final_eval --mode plan --run-dir results/phase7-plan-check
python -m pytest -q
```

The tracked notebook can restore its fixed image/context assets on a clean
checkout. The additive protocol hashes all new runtime/scoring code and its
self-check prompt; the original Phase 6 artifacts/source hashes remain intact.
The bundle needs no Git checkout or published remote inside Colab.

After safely importing the returned ZIP as data:

```powershell
python -m pip install -r requirements-evaluation.txt
python -m scripts.evaluate_final --evidence-root results/phase7-colab-import/RUN
```

The trusted local evaluator matches exported source/config and fixed assets,
reconstructs guarded edits, checks actual PNG hashes and exact decoded pixels,
replays COVER and all comparison decisions, verifies reservations/cache identities,
checks runtime/load/warm-up proofs and accounts for physical reads. It executes
no uploaded Python. Only after these checks does it load held-out truth values.

Outputs include `metrics.json`, `summary.csv`, document bootstrap intervals,
`risk_coverage.json`, PNG/SVG risk–coverage and cost–risk figures, target assessment,
and the full incorrect-output/withheld-supported-field gallery JSON. Curves use
the previously declared threshold grid for description only; the frozen operating
point remains 0.25. Common achievable coverage is reported without extrapolation.
Undefined relative improvements and unmatched cost/risk points remain null.

No actual Phase 7 outputs, numerical target achievement, final plots or G7 pass
are claimed from a CPU plan or invented unit reader. G7 remains pending the real
Colab evidence, local review/scoring and failure inspection. Product/submission
work remains in Phases 8–9.
