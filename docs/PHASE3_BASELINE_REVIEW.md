# Phase 3 baseline evidence — G3 passed

Reviewed the user's `phase3-development-evidence.zip`, archive SHA-256
`999c6b59989e500bbff7e31ba5e200541a24ba7b5fef594cd9b0b3175be30c12`.
Imported unchanged files into
`results/phase3-colab-import/999c6b59989e500b/` (ignored by Git).
No uploaded Python or model code was executed locally.

## Development result

| Measurement | Observed result |
| --- | --- |
| Documents / template families | 20 development invoices, two families |
| Fields evaluated | 180 |
| Correct normalized fields | 178/180 (98.8889%) |
| Entirely correct documents | 18/20 |
| JSON parse failures | 0 |
| Normalization actions / field errors | 0 / 0 |
| Native nulls | 8, matching all eight directly absent fields |
| Non-null originals on directly absent fields | 0/8 |
| Median baseline latency | 40.0997 seconds |
| Baseline latency range | 39.5642–40.5864 seconds |
| Twenty-call wall time | 802.1022 seconds (13.37 minutes) |
| Generation wall time | 795.5195 seconds |
| Peak allocated / reserved GPU memory | 9.8218 / 11.2461 GiB |
| Zero-call replay | All twenty records reused; model not loaded, zero new calls |

The model is Patram1.5-7B at revision
`02bef1fe7f87ee19288aacca852a7314567e3d96`, on Tesla T4 / Python 3.13.18 /
torch 2.10.0 / Transformers 4.57.6 / CUDA 12.8. The precision is partial NF4
4-bit with floating-point vision tower, adapter and output head. Recorded compute
dtype is `torch.bfloat16`; native versus emulated BF16 was not measured.

## Two retained failure cases

Both errors concern the same deliberately ambiguous source date in separate
development families:

| Document | Family | Printed date | Model answer | Expected under the fixed task |
| --- | --- | --- | --- | --- |
| mbi-83c1003e4fa5ddbae9987f28 | stacked_ledger | 03/04/2026 | 2026-04-03 | null |
| mbi-fcdf1cffedf4a60f312689d2 | classic_items | 03/04/2026 | 2026-04-03 | null |

The source does not declare a day/month convention. The pre-existing task and
labels require null for an ambiguous date. Patram chose a particular interpretation
and emitted valid ISO JSON instead. These are unsupported certainty under the
declared policy, rather than character-reading mistakes. A format normalizer
cannot flag the original ambiguity from an already-valid ISO answer alone;
source-grounded verification remains necessary. The original images, labels,
prompt and predictions were not changed after observing these failures.

The two source pages were visually inspected during this review. All other
field values match their frozen development labels. No native model null was
mistaken for a parser-created null, and the eight directly absent fields were
handled correctly. The two ambiguous fields are reported separately from those
eight absent fields.

Machine-readable failure details are in `PHASE3_FAILURE_CASES.json`. They are
development diagnostics, not a reason to discard cases or retune held-out data.

## Resume and provenance checks

The run spans two load sessions: the first produced six baseline records; the
second reused those six and produced the remaining fourteen. Each session has
one warm-up. Thus the evidence contains **22 actual reads**: twenty baseline
reads plus two warm-ups. This is a successful partial resume, not forty repeated
baseline reads. The final live summary's fifteen new calls are fourteen remaining
documents plus its warm-up. Warm-ups took 81.6913 seconds combined; separate
download/load times were 187.4357 and 73.9862 seconds.

Independently verified:

- Frozen dataset, development manifest, prompt, revision and complete runtime/source identities.
- All twenty inference-image copies match their frozen original hashes.
- Every checkpoint digest, raw response, normalization result and model/precision identity.
- Ordered `dev_baseline.jsonl` exactly matches the twenty immutable checkpoints.
- All thirteen archived project source/config/prompt files exactly match trusted local files.
- Source manifest and receipt match the previously reviewed pinned model files.
- Session IDs, actual Patram model classes, warm-up integrity and timestamp ordering.
- Per-call timing/memory bounds, recomputed medians/totals and live/replay summary consistency.
- The later replay references exactly the twenty original record IDs and records no model load or calls.

Both archived summaries retain `pending_evidence_review`, as designed when the
labels remain outside Colab. The independent local review now passes G3.
See `PHASE3_BASELINE_REVIEW.json` for scoring and
`PHASE3_EVIDENCE_VALIDATION.json` for the additional artifact checks.

## Limits and next phase

This is a development-only baseline, not held-out accuracy, calibrated selective
risk or a demonstrated COVER improvement. No calibration or held-out predictions
were generated or scored. Prompt, normalizer, labels and evaluation thresholds
remain unchanged; the release threshold is still unset. The external public
sample and competition quantization rules remain unresolved administrative items.

Checks establish internal consistency of uploaded provenance rather than
independent authentication of a remote GPU. The GPU run was not repeated locally.
Stop at G3. Phase 4's three metamorphic operators are the next implementation
phase; they have not been started by this evidence review.

## Repeat local scoring

```powershell
python -m scripts.evaluate_development --run-dir results/phase3-colab-import/999c6b59989e500b/run --output docs/PHASE3_BASELINE_REVIEW.json
```

The command uses only the development truth, never calibration or held-out labels.
