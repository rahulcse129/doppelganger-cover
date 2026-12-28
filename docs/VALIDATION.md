# Phase 0 validation

Executed in the local Windows workspace using Python 3.12.6, Pydantic 2.12.5,
PyYAML 6.0.3 and pytest 9.2.0. Existing installed CPU dependencies were used;
a fresh virtual-environment installation has not been verified.

| Check | Observed evidence |
| --- | --- |
| `python -m scripts.check_contracts --export-schemas docs/schemas` | Contract validation passed; both hand-authored examples valid; schema files exported; no inference performed |
| `python -m pytest -q` | Final run: 60 passed in 2.67 seconds |
| Frozen evaluation guard (within CLI test) | `--require-frozen` returns exit code 1 for the draft |
| Generated schema guard (within CLI test) | Additional invoice keys rejected; computed released value excluded from writable validation schema |

Tests cover decimal precision and round trips, explicit nulls and zeros, exact
field sets, date ambiguity, unsupported numeric coercions, acceptance conditions,
read-only released values, replay source requirements, valid rectangles, invalid
edits, relation consistency, source/test integrity, runtime metadata isolation,
fatal-error release prevention and experiment configuration failures.
The exported amount schema permits strings, integers and null; it does not
advertise floating-point JSON numbers as valid decimal inputs.

All invented audit data are in-memory unit fixtures explicitly labelled as such.
They are not saved inference evidence. No Patram model was loaded, GPU rented,
dataset generated, held-out experiment run or application launched.

The shell's sandbox launcher failed with a process setup error during this run.
Local checks completed through approved elevated execution after that failure.
No automatic approval rejection occurred.

The repository was initialized under the sandbox account. For elevated read-only
Git inspection, a command-only `safe.directory` exception for this exact path
was used; no global Git configuration was changed. The branch is `main`, with
no commits, remote or publication. A CI workflow is present but has not run on
GitHub.

Remaining evidence belongs to later phases or human administrative decisions:
model access/revision/working precision, live inference and timing, dataset
permissions/frozen splits, calibration, team assignments and exact cutoff.

## Phase 1 setup validation

The user authorized the next phase and selected Google Colab. Implemented the
inference setup, maintained-source notebook builder, pinned prompt/revision,
synthetic smoke renderer, source review, actual-call runner, profile/checkpoint
records, zero-call replay and evidence gate. These are code deliverables; none
is substituted for actual Patram inference evidence.

| Check | Observed evidence |
| --- | --- |
| Linux/Python 3.12 dependency resolution | `uv pip compile` successfully resolved 53 packages into `requirements-colab.lock.txt`; no GPU packages installed locally |
| Notebook build | Self-contained `notebooks/phase1_colab.ipynb`, 15 explicitly whitelisted files including both Python locks, no model outputs or secrets |
| Smoke generation | Three deterministic synthetic PNGs; first and third visually inspected for layout/readability; labels stored separately |
| CPU tests | 92 passed; tests include code-cell syntax, source bundle reproducibility, cache integrity, strict parser failures, source-review binding, precision guards and gate rejection of unsupported summaries |
| Existing contract checker | Passes both invoice examples; frozen evaluation remains intentionally blocked |
| Local preflight and runner | Exit 1 as expected: NO_GPU and MODEL_ACCESS_REQUIRED; no weights or model imported |
| Local Phase 1 gate | Exit 1 as expected; correctly blocks every missing genuine evidence requirement |

The exact custom processor invocation is unverified because the official
example source returned HTTP 401 without gated access. The Colab notebook
requires inspection and confirmation against the pinned example before executing
custom code. NF4 quantization is experimental until demonstrated on the actual
assigned GPU. Neither dependency resolution nor 92 passing CPU tests proves
model/API/CUDA compatibility.

The final Phase 1 boundary remains genuine source-reviewed GPU output on three
pages, ten warmed measurements, manual review and notebook restart/replay
evidence. No weights have been downloaded locally and no measured GPU result
has been claimed. The evaluation policy/configuration remain unfrozen.

### Colab Python 3.13 correction

The user's actual T4 runtime reports Python 3.13.18. The original notebook
rejected it because setup had targeted only Python 3.12. Re-resolved all existing
pins for Python 3.13 / Linux x86_64 with binary wheels required, using the
original 3.12 lock as constraints. Resolution succeeded without changing any
package pins. Added `requirements-colab-py313.lock.txt` and automatic selection
between the two locks; the startup guard now accepts 3.12 and 3.13. Actual GPU
execution and custom-code compatibility on either version remain unverified.

### Uploaded source / adapter correction

The user supplied eleven Python files from the downloaded model snapshot.
Performed a static source/API review without importing or executing that code.
Updated the adapter to use tokenizer chat templating, device-only batch transfer,
processor completion decoding and model-supported last-token logits. Protected
the visual path, adapter and output head from experimental 4-bit replacement
because the model casts image inputs to its visual weight dtype.

The live-session installer embeds only project code and reviewed-source hashes.
It verifies all eleven Python files before updating the adapter and rejects a
started run. CPU tests cover those installer safeguards, recipe calls, completion
slicing and visual-weight protection. Model memory fit, FP16 numerical behavior
and actual T4 inference remain pending. See `PATRAM_SOURCE_REVIEW.md` for limits.

### Restart recovery regression

The user's section 11 worker failed after restart. Inspection found the original
bootstrap could overwrite the adapter patch; the worker's exact source guard
would then reject replay. Added preservation of modified bootstrap files and a
recovery helper that restores only the exact adapter matching the stored review
receipt and full saved-run source fingerprint. It leaves saved evidence intact.
Final CPU suite: 106 passed, including actual bootstrap preservation, successful
exact-source restoration and rejection of other-source or receipt mismatches.
The user's worker error JSON and successful actual replay remain to be confirmed.

### Uploaded Colab evidence — G1 passed

Received `phase1-evidence.zip` and imported it unchanged under the ignored
`results/phase1-colab-import/2e35b01279346aa9/` directory. Reviewed all three
rendered source images and independently recomputed record, source, prompt,
image and label checks; strict JSON consistency; timing sums; source review and
manual-review references; and restart/replay ordering. All checks passed.

Observed 14 actual reads: one warm-up, three correct smoke extractions and ten
profile calls. All 27 smoke fields match, including six nulls. Median warmed
latency is 35.1997 seconds; peak allocated memory is 8.9934 GiB. The later replay
used zero new calls and supersedes the archived RUN_CONFIG_CHANGED error.

`scripts.review_phase1_evidence` reproduces the CPU review; no GPU/model code
was executed locally. `docs/PHASE1_EVIDENCE_REVIEW.json` records recomputed
measurements and limitations. The full CPU regression suite still passes:
106 tests. The draft contract checker passes while final evaluation remains
blocked on six data/development/calibration prerequisites. Only verified model
metadata was promoted; risk threshold and final freeze remain unset.

## Phase 2 synthetic dataset validation

Generated the requested 100 pages with seed 20261225 and ten exclusive template
families: two development families (20 pages), three calibration (30), five
held-out (50). All ten source variation profiles occur in every family. Freeze
digest: `2092e58bda2b3b767c20d2ce437abecef2c68bbdcfd8961674b2709329a8ebdd`.

Validated all image and metadata hashes, counts, canonical/displayed labels,
explicit arithmetic, region bounds, dependencies, family/lineage isolation and
runtime/evaluation separation. No duplicate images or cross-split families.
Observed 900 field labels (850 supported, 40 directly absent, ten ambiguous)
and 870 nonempty value regions. No runtime manifest includes truth or boxes.

Inspected all ten layout thumbnails and four full-resolution cases, including
Indian grouping, mild scan, ambiguous date and repeated evidence. Exported a
6,139,387-byte full dataset ZIP and 6,103,190-byte runtime-only ZIP. The latter
contains no evaluation files. Generator reproducibility and semantic corruption
tests passed. Full suite: 128 tests passed in 10.40 seconds. No GPU inference or
model-based selection occurred. The external public sample remains pending.
See `PHASE2.md` and the machine-readable `PHASE2_VALIDATION.json` for evidence.

## Phase 3 handoff validation

Implemented bounded single-frame image and optional one-page PDF ingestion;
strict nine-key JSON parsing; exact Decimal normalization; currency/date actions;
native-null versus review-null separation; development-only image/manifest
loading; immutable raw/parsed checkpoints; genuine-cache-only replay; and a
separate local development scorer. No existing Phase 1 fingerprinted file was
changed, and no frozen Phase 2 source was modified.

Built `notebooks/phase3_colab.ipynb` with twenty source images and no labels,
boxes, calibration or held-out images. All code cells compile and have no saved
outputs. A temporary test-only reader exercises an initial twenty-document run
plus warm-up and confirms byte-identical exported predictions/records on replay
without loading a reader again. These fixtures never count as actual evidence.

Full CPU suite: 166 passed in 18.18 seconds. Phase 3's 38 tests cover file limits,
actual format checks, optional PDF rendering/page-count rejection, currencies,
date ambiguity, invalid JSON structures, audit/cache integrity, input isolation,
bundle contents and round-trip replay. Actual GPU baseline and independent
development-label scoring remain pending the user's Colab evidence archive.

Final Phase 3 checks extended the suite to 170 passing tests (14.90 seconds),
including four hand-checked scorer denominator cases and clean-checkout recovery
of frozen development assets from the tracked notebook. The actual local CLI
validated inputs then exited 1 with SETUP_BLOCKED (NO_GPU and missing HF_TOKEN),
before any model download/load. Rechecked the original Phase 1 evidence against
the unchanged reader/source fingerprint; it still passes. G3 remains pending
actual Colab baseline output and independent development scoring.

## Phase 3 uploaded evidence review — G3 passed

Imported `phase3-development-evidence.zip` unchanged into the ignored directory
`results/phase3-colab-import/999c6b59989e500b/`. Archive digest:
`999c6b59989e500bbff7e31ba5e200541a24ba7b5fef594cd9b0b3175be30c12`.
No archived code/model was executed and no new GPU calls were made.

The existing trusted CPU evaluator passes the model/source/prompt/dataset/cache
checks and scores 178/180 normalized development fields (98.8889%). All twenty
records parse without normalization errors/actions. Eight native nulls match
all eight directly absent source fields. Both errors are model resolutions of
03/04/2026 to 2026-04-03; inspected both source pages and retained the failures.

Additionally matched all thirteen archived project files to trusted source,
every input-image copy to original hashes, the JSONL export to all checkpoints,
both load sessions and warm-up records, recorded measurement bounds, summaries
and the later zero-call replay. The batch resumed after six documents and added
fourteen; with two warm-ups, twenty-two actual reads are recorded. Median
baseline latency is 40.0997 seconds; baseline wall time totals 802.1022 seconds.
Original and replay predictions are identical and all twenty source IDs match.

Saved scoring, artifact audit and preserved failure cases under docs/PHASE3_*.json
and the human-readable PHASE3_BASELINE_REVIEW.md. Updated phase status only;
source, prompt, normalizer, labels, budgets and calibration thresholds remain
unchanged. The local code was not modified, so the existing 170-test result
remains applicable. This is not held-out evidence or a COVER improvement.

## Phase 4 operator validation — G4 construction gate passed

Final CPU suite: **194 passed in 19.39 seconds**, including 24 new operator/oracle
tests. Repeated construction preserves image/mask/audit identity and original
bytes. Tests reject unsafe or unknown evidence, broken dependencies, unreadable
replacement fit and conflicting saved artifacts. Oracle tests distinguish parse
failure, native null, normalization failure, exact/Decimal disagreement and
money-only tolerance; they use labelled unit fixtures, not model evidence.

Ran `scripts.operator_diagnostics` on the actual twenty Phase 3 development
baselines, with explicitly metadata-assisted source localization. Of sixty
candidates, 52 are valid constructions and eight are ineligible: six scan-surface
skips and two absent supplier sources. The separate consistent six-field numeric
swap is valid. Inspected the labelled operator preview and numeric example.
All frozen source hashes remain unchanged. No calibration or held-out model
outputs were used, and no new model calls were made. Model relation pass rate is
null. See `PHASE4.md` and `PHASE4_VALIDATION.json` for scope and receipts.

## Phase 5 implementation and pilot packaging — G5 pending real outputs

Final full CPU suite: **227 passed in 80.17 seconds**. The 33 new tests cover
zero/one/two follow-ups, seconds admission, actual overruns, deterministic ties
and cost ranking, whole-schema sharing and identical-image deduplication,
cross-budget cache reuse, changed/tampered inputs, interrupted attempts,
single-worker locks, parse errors/timeouts, sticky relation failure, native nulls,
calibration identity checks, source-preserving decisions and the complete
original-extraction-to-decision path. All invented readers are explicitly unit
fixtures in pytest temporary storage. They are not GPU evidence; the independent
pilot gate rejects their UNIT_ONLY runtime metadata.

The fixed five-page CPU plan validates the reviewed actual Phase 3 baseline
records and yields eleven valid candidates and four skips. Built and syntax
checked every cell in the self-contained `phase5_colab.ipynb`; the bundle contains
only five development images, their actual baselines, diagnostic evidence and
whitelisted runtime files. No calibration/held-out pages or truth values are
embedded. Generator boxes and answerability are explicitly metadata-assisted.
The builder can recover its fixed assets from the tracked notebook on a clean
checkout. Notebook live/resume/zero-call-replay behavior passes CPU integration
tests, but GPU compatibility for the new selected follow-ups is still unverified.

Local live preflight exits 1 with SETUP_BLOCKED (NO_GPU and missing HF_TOKEN),
before model loading or download. The existing contract checker still passes and
retains all four final-evaluation blockers: external permission, transformed test
timing, final seconds budget and calibrated/frozen release policy. Pilot settings
are separate; no development threshold is invented. G5 remains In progress until
actual Colab follow-up artifacts and independent review exist. See `PHASE5.md`
and `PHASE5_VALIDATION.json`.

Revalidated all 100 frozen source pages: the Phase 2 dataset SHA remains
`2092e58bda2b3b767c20d2ce437abecef2c68bbdcfd8961674b2709329a8ebdd`.
Re-ran the trusted Phase 1 evidence reviewer against its unchanged source
fingerprint; G1 still passes. No historical model adapter/parser or baseline
fingerprinted source was changed during Phase 5.

## Phase 5 uploaded evidence — G5 passed for diagnostic development pilot

Imported `phase5-development-evidence.zip` unchanged under
`results/phase5-colab-import/dfb8ac4944320973/`. Archive SHA256:
`dfb8ac494432097384bf2a96515501a2884042d4487e62d8fd5bbd38c43da7da`.
All exported source/config/prompt bytes match trusted local files. Fixed source,
baseline and diagnostic evidence assets match the manifest; the model code review,
T4 runtime and load session match the pinned reader. No uploaded code was executed.

Independently replayed all five document decisions, selected rankings, coverage,
relations and budget costs using actual saved responses only. Eight genuine
follow-ups and one warm-up are accounted for; all 66 applicable relations pass.
Four active documents use two reads each and remain below the 100-second cap;
the scan uses none. Actual follow-up total is 350.2329 seconds, median 43.8539;
zero overruns, parse errors, timeouts or token-limit truncations. Replay has eight
hits, zero new reads/warm-ups, no model loading and identical results.

The initial reviewer rejected cross-platform PNG compression differences despite
identical decoded pixels. Corrected only the reviewer to compare exact image/mask
pixels, dimensions, modes and metadata, bind actual archived bytes to their audit
hashes and retain those hashes for cache replay. All eleven candidate pairs match.
New tests reject changed pixels, mask pixels, hash claims and expected relations.
Full regression: **232 passed in 47.54 seconds**. Historical fingerprinted engine
and reader sources, the frozen dataset, original responses and uploaded artifacts
were not changed.

All 43 non-null originals remain review; the original null date and absent supplier
abstain. The ambiguous date still outputs 2026-04-03 in both follow-ups; it earns
no invariant pass and remains a known unsupported interpretation. Passing 66
relations does not prove original correctness or an improvement. Calibration,
runtime localization, unseen live verification and held-out evaluation remain
pending. See `PHASE5_PILOT_REVIEW.md` and its recomputed JSON receipt.

## Phase 6 setup — actual calibration and freeze pending

CPU regression: **242 passed in 74.45 seconds**, including ten new tests covering
hand-calculated metric denominators, failed parsing/native-null distinctions,
immutable original releases, seeded document bootstrap, prespecified calibration
selection/fallback, split-isolated notebook cells and complete thirty-page
collection/practice/replay with a labelled unit-only reader. Unit outputs remain
in pytest temporary storage and never constitute actual model evidence.

Built `phase6_colab.ipynb` (thirty calibration images, one separate practice image,
no truth values or held-out images). The CPU plan verifies all fixed source and
evidence hashes with zero model calls. Development-only cost receipt derives a
50-second estimate from the eight independently verified Phase 5 reads. Collection
keeps the 2-read/100-second maximum; threshold/default-budget selection remains
pending actual calibration. Practice supplies no hidden localization and must
fail closed to review/abstain. No final.yaml or frozen policy is fabricated.

The repository has no source commit yet. Actual calibration/practice outputs,
independent evidence review, scored operating-point selection and source-commit
freeze remain G6 requirements. Held-out outputs were not opened and no GPU/model
was loaded locally. See `PHASE6.md` and `PHASE6_VALIDATION.json`.

## Phase 6 actual calibration and freeze

Uploaded archive SHA256:
`26c96e1623c497a931cd8957b509507f6cfb97e879aa87d71e2a187b53253f84`.
Trusted review verifies source/config/assets, model review/runtime, reservations,
cache envelopes, exact decoded edit/mask pixels, every document's selection and
cost, practice and zero-call replay. Accounted for thirty baselines, 54 follow-ups,
one practice and one warm-up. All 462 collection relations pass; no errors or
overruns. Replay has 85 cache hits with no model load. Uploaded code was not run.

Prespecified calibration-only selection chooses one follow-up/50s and threshold
0.25: 228/270 accepted, zero observed accepted errors; 27/255 correct answerable
originals withheld. All four original errors are blocked by diagnostic metadata,
with zero failed relations. Do not claim runtime detection or held-out gains.

Full regression: 247 tests passed in 70.10s, with five freeze guards rerun after
final guard changes. Final.yaml, final.policy.json and final.freeze.json bind
source commit `b457273fbd1565a585b92ddb291257aac1580d12`. The final contract
passes --require-frozen with no blockers and freeze source/artifact checks pass.
Scope is synthetic diagnostic; unverified external pages count zero. Practice
demonstrates safe unlocalized review only. No held-out inference was started.

## Phase 7 setup — actual held-out collection pending

Full CPU regression: **259 passed in 154.50 seconds**, including twelve new
tests for comparison ordering, shared historical costs, fixed/random/exhaustive
caps, frozen-policy value preservation, invalid JSON/native nulls, reserved-read
replay, notebook split isolation, full fifty-document/six-method live/replay
control flow with a labelled unit reader, audit comparison and standalone charts.
All invented outputs/figures stay in pytest temporary storage and are not model
evidence. No held-out truth values were scored locally.

Verified the original Phase 6 commit/artifact hashes without modification. Built
the held-out notebook with fifty fixed images/five families, diagnostic contexts
and no truth-value files. Locked added method/scoring/self-check source hashes in
phase7.protocol.json before any actual final responses. The local plan requests
zero model calls, keeps threshold 0.25 and one-read/50s matched caps, and discloses
the exhaustive/self-check reference workload (about 231 reads, up to 251 initially).

Collection/replay and the trusted local replay-then-score evaluator are prepared.
Actual Colab outputs, method scores, bootstrap/curves, target assessment and
failure inspection remain pending. CPU tests cannot pass G7. No automatic runtime
localization, external sample or held-out numerical gain is claimed.
