# Phase 6 — Reviewed calibration and diagnostic evaluation freeze

**G6 passed for the metadata-assisted synthetic experiment.** The operating point
is **one follow-up, 50 estimated seconds, threshold 0.25**. Selection follows the
rule specified before calibration. It is not a held-out performance result or a
claim of reliable runtime localization.

## Evidence and independent checks

Imported `phase6-calibration-evidence.zip` unchanged under
`results/phase6-colab-import/26c96e1623c497a9/`. Archive SHA256:
`26c96e1623c497a931cd8957b509507f6cfb97e879aa87d71e2a187b53253f84`.
Its 518 entries contain 5,903,933 compressed bytes and 8,136,211 uncompressed bytes.
No uploaded code was executed. The trusted local reviewer made zero model calls.

Matched exported runtime source/config/prompt bytes, prior model source review,
T4/software identity, all calibration/practice asset hashes and load/warm-up
records. Reconstructed all guarded edits and verified exact decoded pixels/masks
while retaining actual Colab PNG byte hashes. Replayed every selection, expected
relation, decision and budget from genuine selected responses. Checked baseline
reservations, inference envelopes, raw normalization, memory measurements, summary
costs, and zero-call replay. Calibration labels were opened only after collection
verification; held-out predictions were not opened or generated.

| Collected evidence | Observation |
| --- | ---: |
| Calibration pages / families | 30 / 3 |
| Actual original reads | 30 |
| Actual selected follow-ups at collection maximum | 54 |
| Separate new practice read / warm-up | 1 / 1 |
| Total actual reads | 86 |
| Collection relation outcomes | 462 pass, 0 fail |
| Baseline reader time | 1,296.7826 seconds |
| Follow-up reader time | 2,271.5992 seconds |
| Actual budget overruns / inference errors | 0 / 0 |
| Replay | 85 cache hits, no generation/warm-up/model load |

The practice source is outside every frozen split. Its nine extracted values
match the inspected source, but no boxes/answerability were supplied: all fields
remain review and it performs zero follow-ups. This validates the safe fallback
for an unlocalized input, not selective runtime acceptance.

## Prespecified calibration selection

Evaluated the fixed threshold grid at budgets zero, one and two. Lower-budget
replay selects before reading responses and cannot generate missing outputs.
The objective requires at least thirty accepted fields and empirical selective
risk at most 2%; prefer least cost among points reaching 80% coverage, then the
specified coverage/threshold/budget tie-breaks. No grid, risk features or labels
were changed after seeing outputs.

| Selected point, calibration only | Count / denominator | Value |
| --- | --- | ---: |
| Original normalized exact match | 266 / 270 | 98.52% |
| Accepted coverage | 228 / 270 | 84.44% |
| Incorrect accepted | 0 / 228 | 0 observed |
| Incorrect accepted / all fields | 0 / 270 | 0 observed |
| Incorrect originals withheld | 4 / 4 | 100% |
| Correct answerable originals withheld | 27 / 255 | 10.59% |
| Original absent-field hallucinations | 1 / 12 | 8.33% |
| Selected relation outcomes | 234 / 234 | All pass |

The selected point uses 27 follow-up reads, with 1,149.9740 seconds historical
reader time. Three scan pages have no eligible edits. Decisions are 228 accepted,
31 review and eleven abstain. Original values are preserved; no replacements are
released. Seventy-eight candidate constructions are valid, twelve ineligible and
none invalid. No unselected third-candidate responses were needed for these COVER
budget trials. Fixed/random/exhaustive comparisons remain Phase 7 work.

**The four withheld errors were not detected by failed transformations.** Three
dates resolve ambiguous `03/04/2026` as `2026-04-03`; one absent supplier is
hallucinated as `Vikreta`. All have zero failed relations. Known diagnostic
answerability/localization guards block their release. The errors and their actual
reasons are preserved in [the review JSON](PHASE6_CALIBRATION_REVIEW.json).
These results depend on generator metadata and cannot be represented as automatic
runtime error detection or a causal improvement from COVER selection.

The 2,000-replicate document bootstrap has a coverage interval of 74.07–93.70%.
Zero-error resampling produces degenerate zero risk bounds because it cannot
invent unseen errors; that is not an upper guarantee of future risk. There are
only three calibration families. All selected scores are calibration results.

## Frozen artifacts

- [Final experiment](../configs/final.yaml): one follow-up, 50s estimate/cap,
  threshold 0.25 and frozen policy settings.
- [Policy receipt](../configs/final.policy.json): calibration-only origin and
  exact inference identity binding.
- [Freeze record](../configs/final.freeze.json): timestamp, dataset/prompt/source
  hashes, model/precision configuration, comparison protocol and limitations.
- Source commit: `b457273fbd1565a585b92ddb291257aac1580d12`.

The source commit pins the measurement and selection implementation. A subsequent
artifact commit adds the issued freeze/documents without changing that source.
The draft `configs/eval.yaml` remains historical; use `configs/final.yaml` with
its freeze record for the final synthetic experiment. The deferred public sample
is explicitly zero in that experiment because permissions/compatibility remain
unverified. It is not silently counted as external evaluation.

```powershell
python -m scripts.freeze_evaluation --verify
python -m scripts.check_contracts --config configs/final.yaml --require-frozen
python -m scripts.review_calibration --evidence-root results/phase6-colab-import/26c96e1623c497a9
```

Full CPU regression: 247 passed; five freeze guards also rerun after final guard
changes. The freeze verifies committed source bytes and final artifacts. No later
phase has started. Held-out gains, automatic localization, external data and
competition eligibility of partial quantization remain unverified.
