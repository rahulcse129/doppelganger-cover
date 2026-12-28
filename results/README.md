# Experiment outputs

Reviewed Phase 1 and Phase 3 genuine Colab records are imported under
`phase1-colab-import/` and `phase3-colab-import/`. Their tracked review receipts
are in `docs/`. Phase 4's `phase4-operators/` contains metadata-assisted development
test copies, masks and construction audits only, with zero follow-up inference.
It is not evidence of model agreement or reliability improvement.

Phase 5 local `phase5-*-plan/` or `phase5-final-plan/` outputs are construction
plans only. `phase5-local-preflight/` records the expected missing-GPU/token block.
The actual Phase 5 archive is now imported unchanged under
`phase5-colab-import/dfb8ac4944320973/`. Eight follow-ups and one warm-up pass
trusted local source, budget and replay review; see `docs/PHASE5_PILOT_REVIEW.md`.

Future outputs must include model/prompt/config provenance, raw and normalized
predictions, source hashes, timings, relation traces, denominators and failures.

Generated artifacts are ignored by default. Do not put illustrative contract
examples here or report proposed targets as achieved metrics. Replay requires
saved actual model outputs and must be clearly labelled historical.

Phase 6 actual calibration is imported unchanged under
`phase6-colab-import/26c96e1623c497a9/`. Review and operating-point sweep are in
`docs/PHASE6_CALIBRATION_*.json`; issued freeze artifacts are `configs/final.*`.
Raw outputs stay ignored. No held-out inference has been run by this workflow.

Phase 7 local plans are not model evidence. The new held-out collector will save
actual baseline/reference/self-check records, per-method decisions and zero-call
replay under its independent run folder. No genuine Phase 7 archive or held-out
metrics have been received yet. Independent scoring uses the frozen protocol.
