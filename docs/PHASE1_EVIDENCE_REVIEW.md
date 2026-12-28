# Phase 1 evidence review — G1 passed

Reviewed the user's `phase1-evidence.zip`, archive SHA-256
`2e35b01279346aa9432e6e9d9ad5932c835ec48454b598a56409c95c69af2b9b`.
Imported unchanged artifacts into
`results/phase1-colab-import/2e35b01279346aa9/` (ignored by Git).
No archived code or model was executed during review.

The archive's `g1_gate.json` reports Passed. Independently recomputed cache
payload digests, source/model/prompt/image identities, strict raw-to-normalized
JSON consistency, source/label comparisons, timing aggregates, manual-review
references, session ordering and zero-call restart replay. The checks pass.
Machine-readable summary: `PHASE1_EVIDENCE_REVIEW.json`.

## Observed execution

| Item | Observed value |
| --- | --- |
| Reader | bharatgenai/Patram1.5-7B, actual Patram15 model/processor classes |
| Revision | `02bef1fe7f87ee19288aacca852a7314567e3d96` |
| Hardware / environment | Tesla T4, Python 3.13.18, CUDA 12.8, torch 2.10.0, Transformers 4.57.6 |
| Precision | NF4 4-bit language layers; vision tower, adapter and output head unquantized |
| Recorded compute dtype | `torch.bfloat16`; native versus emulated execution was not measured |
| Actual reads | 14: one warm-up, three smoke reads, ten profile calls |
| Smoke correctness | 27/27 fields match on three fixed synthetic pages, including six nulls |
| Median warmed call | 35.1997 seconds |
| Warmed range | 32.8625–36.3532 seconds |
| Ten-call total | 346.8118 synchronized wall seconds |
| All fourteen reads | 485.4826 synchronized wall seconds |
| Download and model load | 206.5331 seconds, separately recorded |
| Peak allocated / reserved | 8.9934 / 9.5215 GiB |
| Restart replay | Changed notebook-session IDs; 13 planned records reused, model not loaded, zero new calls |

All 14 records have valid JSON, no timeout and no token-cap termination. The ten
profile calls repeat the same three setup images; they are ten actual reads,
not ten additional independent documents. Their outputs also match the setup
labels. The operator's manual-review receipt references the exact three smoke
record IDs. Snapshot Python hashes match the previously reviewed source upload,
and the combined project source fingerprint matches the maintained local code.

The three source images were checked against their labels and visible content.
The source and test data are fictional and contain no real personal records.

## Historical messages and current state

The archived `last_error.json` records the earlier RUN_CONFIG_CHANGED failure
at 15:40:44 UTC. The successful zero-call replay is later, at 15:44:01 UTC.
`gpu_profile.json` still lists generic manual-review/restart reminders because
the summarizer emits them independently of the final gate. The actual review,
restart and resume artifacts satisfy those requirements. Keep the historical
files intact; `g1_gate.json` and the independent evidence check establish the
final phase status.

## Scope of the result

This is a successful setup proof on three fixed synthetic pages. It is not
held-out accuracy, a confidence interval, proof of zero silent errors or a COVER
gain. The record reports BF16 compute on T4, so do not relabel this run FP16 or
claim native BF16 hardware support. Preserve the actual measured configuration
for comparisons; changing compute dtype needs a separately identified run.
Final competition quantization restrictions remain an administrative open item.

Promoted only the observed model revision, 4-bit precision and reviewed-code
status into the draft evaluation config. Dataset splits, development timing
estimates, calibration threshold and final-evaluation freeze remain pending.
The smoke median is a planning observation, not a frozen candidate cost model.

Hashes establish internal consistency of uploaded evidence, not independent
authentication of a remote execution. The local review did not rerun the GPU.

## Repeat the CPU verification

From the project root after importing the archive into the stated directory:

```powershell
python -m scripts.review_phase1_evidence --evidence-dir results/phase1-colab-import/2e35b01279346aa9 --output docs/PHASE1_EVIDENCE_REVIEW.json
```

The verifier reads data and local project source only. It does not import the
uploaded model code, load weights or perform inference. Work stops at the passed
G1 gate; Phase 2 benchmark generation has not started.
