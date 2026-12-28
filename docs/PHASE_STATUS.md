# Phase status

Status vocabulary: **Not started**, **In progress**, **Blocked**, **Passed**.
Code existence alone does not prove actual inference, evaluation or agreement.

## Phase 0 — Scope and contracts

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 0.1 Repository and conventions | Passed | Local `main`, `.gitignore`, `.env.example`, README, package/module structure; public hosting remains a delivery task |
| 0.2 Schema and examples | Passed | `src/schema.py`, two validated JSON examples, audit contract, generated schemas and 60 passing contract tests |
| 0.3 Evaluation contract and restrictions | Passed | Validated draft `configs/eval.yaml`, evaluation denominators, data restrictions and decision log; final evaluation intentionally unfrozen |
| 0.4 Owners and exact cutoff | Blocked | Implementation owner documented; human team assignments and registered portal deadline are unavailable |

**G0: Technical foundation passed; administrative evidence pending.** Local
technical checks passed; see `docs/VALIDATION.md`. Human team agreement is not
inferred. Team assignments and the exact cutoff remain unconfirmed. The user
explicitly authorized Phase 1 and selected Google Colab in the next turn; these
administrative items do not prevent the authorized setup work.

## Phase 1 — GPU proof

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 1.1 Access, GPU and storage | Passed | Uploaded Colab environment/load records: Tesla T4, Python 3.13.18, CUDA 12.8; actual weights loaded |
| 1.2 Official load / precision | Passed | Reviewed pinned source and actual Patram15 classes; NF4 language layers, floating visual path/head; recorded compute dtype torch.bfloat16 |
| 1.3 Three actual extractions | Passed | Raw/normalized responses match 27/27 source fields, including six nulls; operator manual-review receipt present |
| 1.4 Ten warmed timing calls | Passed | Ten distinct measured calls, median 35.20 seconds; 8.99 GiB peak allocated, 9.52 GiB peak reserved |
| 1.5 Checkpoint and restart/resume | Passed | Fourteen intact records including warm-up; changed notebook session; later replay checks 13 planned records with zero model loads/new calls |

**G1: Passed for the uploaded Colab smoke/profile run.** Independently checked raw
JSON, normalized outputs, image/label/source/cache hashes, timing sums, review
receipts and restart/replay. The old RUN_CONFIG_CHANGED error predates the
successful replay and is retained as history. See `PHASE1_EVIDENCE_REVIEW.md`.
This is not held-out evaluation or evidence that COVER improves extraction.
Quantization eligibility for final competition submission remains unconfirmed.

## Phase 2 — Synthetic data foundation

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 2.1 Seeded independent layouts | Passed | 100 rendered invoices; ten unique family geometries, ten variation profiles per family; scripts/generate.py |
| 2.2 Truth, regions and dependencies | Passed | 900 field labels, 870 value regions; explicit dependency/removal guards; evaluation metadata excluded from runtime manifests and runtime-only ZIP |
| 2.3 Family-level split and hashes | Passed | 20 development / 30 calibration / 50 held-out; 2/3/5 exclusive families; immutable source manifest copied to configs/morphbench-india-v1.freeze.json |
| 2.4 External compatible public data | Blocked / deferred | No external pages counted; permissions and mapping pending. Synthetic-only scope and justification recorded in docs/PHASE2.md |
| 2.5 Validation and visual QA | Passed | All 100 pages pass labels/schema/arithmetic/box/hash/leakage checks; ten-family contact sheet and four full-resolution cases inspected; 128 CPU tests pass |

**G2 synthetic foundation: Passed.** The requested synthetic dataset is generated,
frozen and packaged. The external-data task remains pending; do not claim twenty
public samples or a completed external evaluation. See `PHASE2.md` and
`PHASE2_VALIDATION.json`. Subsequent development inference is recorded below;
calibration and held-out inference remain pending.

## Phase 3 — Development baseline

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 3.1 Safe ingestion | Passed | Bounded PNG/JPEG and optional single-page PDF rasterization, original/raster hashes, immutable input copies; CPU tests passed |
| 3.2 Pinned Patram baseline adapter | Passed | Actual twenty-page Colab output from pinned Patram classes/source, partial 4-bit T4 configuration; source bytes and provenance independently matched |
| 3.3 Normalization and raw audit | Passed | Decimal-safe JSON numbers/currency/grouping, unambiguous dates, ambiguous-date review, native null separation, invalid schema rejection; raw output retained |
| 3.4 Actual development baseline and replay | Passed | Twenty intact raw/normalized records, 178/180 fields match; no parse failures; six-plus-fourteen partial resume and complete zero-call replay verified |

**G3: Passed on independently reviewed uploaded development evidence.** See
`PHASE3_BASELINE_REVIEW.md` and its JSON scoring/artifact reports. Two ambiguous
date assumptions are retained as actual errors. The twenty-page result is not
held-out evidence or a COVER gain. The separate external public-data item and
final evaluation freeze remain pending.

## Phase 4 — Counterfactual operators

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 4.1 ValueSwap | Passed | Complete occurrence edits, shared numeric-component consistency, replacement/invariant relations and negative tests |
| 4.2 EvidenceDrop | Passed | Dependency closure removes direct, repeated and derivable numeric evidence; native-null oracle; absent/unknown targets skip |
| 4.3 DistractorShift | Passed | Validated supported target, independent changed component and dependency-conflict rejection |
| 4.4 Relation oracle | Passed | Exact IDs/dates, Decimal and optional money-only tolerance, native-null/normalization distinction; invalid or uninferred edits never pass |
| 4.5 Integrity and preview | Passed | Separate hashed copies/masks, unchanged source and outside-mask pixels, repeatability/collision checks; labelled development preview |

**G4 construction gate: Passed.** 194 CPU tests pass. Sixty metadata-assisted
development candidates produce 52 valid constructions and eight skips; a separate
six-field numeric example also passes construction. Frozen sources are unchanged.
See `PHASE4.md` and `PHASE4_VALIDATION.json`. There are zero new model calls and
no measured model relation pass rate. Synthetic regions are rejected in runtime
mode; automated runtime localization and the actual inference pilot remain
unimplemented. No reliability gain or release decision is claimed.

## Phase 5 — COVER engine and development pilot

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 5.1 Risk, dependency coverage and costs | Passed for implementation | Transparent heuristic.v1, field/relation coverage, validated Phase 4 graph and provisional per-candidate cost |
| 5.2 Scheduler, budget, deduplication and cache | Passed for CPU validation | Deterministic utility/cost ranking, caps, measured-time feedback, shared-image cache keys, durable reservations and single-worker locks |
| 5.3 Actual shared Patram inference | Passed for uploaded diagnostic pilot | Eight actual follow-ups, one warm-up; 66 passing shared relations, no inference errors; source and zero-call replay independently verified |
| 5.4 Accept/review/abstain | Passed for implementation | Original values preserved, errors fail closed; accept branch requires matching frozen calibration receipt; pilot has none and reviews non-null originals |
| 5.5 Edge-case integration tests | Passed for CPU validation | Zero/one/two-test caps, insufficient budget, actual overrun, relation failure, invalid JSON, timeout, no eligible edits, cache reuse, interrupted/concurrent calls and full pipeline |

**G5: Passed for independently reviewed metadata-assisted development evidence.**
Five fixed pages reuse actual Phase 3 baselines. Eleven candidates are valid and
four skipped; eight actual follow-ups plus one warm-up satisfy 66 relations,
with no budget overruns. Median follow-up latency is 43.85 seconds. Replay has
eight hits, zero new calls and identical decisions/costs. Verified exact decoded
pixels across Windows/Colab PNG encoding differences, preserving archived hashes.
All 43 non-null originals remain review; two original nulls abstain. The known
ambiguous-date error persists and earns no invariant evidence. Source regions and
answerability are explicitly metadata-assisted; calibrated policy, live runtime
localization and reliability gain remain unestablished. See
`PHASE5_PILOT_REVIEW.md`, its JSON receipt and `PHASE5_VALIDATION.json`.

## Phase 6 — Calibration and freeze

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 6.1 Development timing/utility | Passed for development estimate | Eight verified reads yield 50s admission estimate; eligibility-based utility; small-sample limitation retained |
| 6.2 Actual calibration | Passed | Thirty genuine baselines, 54 follow-ups, one practice read and one warm-up; exact source/assets and zero-call replay verified |
| 6.3 Threshold/default budget | Passed for diagnostic experiment | Prespecified rule selects threshold 0.25, one follow-up/50s; 228/270 accepted, zero observed accepted errors on calibration |
| 6.4 Metrics | Implemented; CPU validation recorded separately | Explicit counts, null denominators, failed parses, native nulls, shared relations and document bootstrap |
| 6.5 Replay/live practice | Passed for safe fallback | All 85 records replay without model loading; distinct live practice source has no hidden boxes and routes to review |
| 6.6 Commit/config freeze | Passed for synthetic diagnostic scope | Committed source, final.yaml, calibrated policy receipt and hash-bound freeze verified; held-out inference not started |

**G6: Passed for metadata-assisted synthetic scope.** See
`PHASE6_CALIBRATION_REVIEW.md`. All four baseline errors are blocked by diagnostic
answerability/localization guards, with zero failed transformation relations;
do not claim automatic runtime detection. External pages remain deferred, runtime
localization unverified, and held-out results unopened. Frozen source commit is
`b457273fbd1565a585b92ddb291257aac1580d12`. Full CPU suite: 247 passed.

## Phase 7 — Held-out collection and final comparisons

| Task | Status | Evidence / remaining dependency |
| --- | --- | --- |
| 7.1 Actual held-out reads | In progress | Fifty held-out sources/five families packaged; durable live/replay runner; actual Colab evidence pending |
| 7.2 Method comparison | Implemented for collection | Vanilla, self-check, fixed, seeded random, exhaustive and frozen COVER; shared keyed reads; additive protocol locked before responses |
| 7.3 Metrics and targets | Implementation prepared | Trusted replay-then-score evaluator, frozen metrics/bootstrap and target assessment; actual scores pending |
| 7.4 Curves and uncertainty | Implementation prepared | Standalone PNG/SVG risk–coverage and cost–risk outputs; real figures await actual outputs |
| 7.5 Failure inspection | Pending real outputs | Preserve all incorrect outputs and withheld supported fields; no difficult cases omitted |
| 7.6 Reproduction | CPU validation recorded separately | Self-contained seven-cell notebook, source/artifact guards, checkpoint and zero-call replay; actual replay pending |

**G7: In progress.** Frozen Phase 6 artifacts remain unchanged. This is explicitly
metadata-assisted synthetic evaluation; no held-out performance or target
achievement is claimed until actual outputs pass review. See `PHASE7.md`.

## Remaining phases

| Phase | Status | Exit evidence required |
| --- | --- | --- |
| 1 GPU proof | Passed | Independently reviewed uploaded pinned Colab extraction/profile/restart artifacts |
| 2 Data foundation | Synthetic foundation Passed; external item pending | Frozen 100-page dataset, isolated families, validated annotations and ZIP handoffs |
| 3 Reading pipeline | Passed | Twenty verified development predictions, preserved error cases, successful partial resume and zero-call replay |
| 4 Test operators | Construction gate Passed | Three guarded repeatable operators; 194 CPU tests; 52 valid development edits, eight skips; no follow-up model evidence |
| 5 COVER engine | Passed for diagnostic development pilot | Eight genuine follow-ups, 66 passing relations, enforced budgets and independently reproduced zero-call replay |
| 6 Calibration/freeze | Passed for synthetic diagnostic scope | Actual calibration/practice, selected threshold/budget, source commit and verified freeze artifacts |
| 7 Final evaluation | In progress; Colab collection ready | Genuine held-out comparisons, raw counts, curves, uncertainty and failure review pending |
| 8 Product and QA | Submission overview implemented; live product pending | User-authorized static page shows genuine replay/calibration and pending held-out status; unseen upload/model/error workflows remain unimplemented |
| 9 Submission | Not started | Public reproduction, final write-up/video and portal receipt |

No mocked output counts as successful inference or evaluation. Do not move later
phases to Passed while their evidence is missing.
