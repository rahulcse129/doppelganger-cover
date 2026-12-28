# Decision log

## D001 — Phase 0 scope

Implement the supplied plan sequentially, with a CPU-friendly Python package.
The initial product handles one page and one line item in INR. Patram alone
reads document content. No full model training, automated correction/payment,
authenticity certification, tax advice, multi-page processing or elaborate UI.
This follows sections 3–4 and 10 of the playbook and Phase 0 of the build plan.

## D002 — Canonical types

Freeze schema `invoice.single_line.v1` with nine mandatory nullable fields.
Use Decimal for quantities/money, percentage points for tax rate, and ISO dates.
Reject unknown fields and unsafe numeric coercions. Preserve raw and original
normalized output; compute the released value from status. Unsupported evidence
stays null. Do not treat null as zero or infer unstated tax/arithmetic assumptions.

## D003 — Evaluation is not yet frozen

Preserve the plan's provisional counts, seed, methods and targets in
`configs/eval.yaml`. Keep timing estimates, model commit, precision and release
threshold unset until genuine GPU/development/calibration evidence exists.
Contract validation may pass while evaluation readiness remains false.

## D004 — Local repository and branches

Initialize a local Git repository with `main`; subsequent phases use
`phase/<number>-<topic>`. Do not create a remote, push, publish, rent hardware
or spend money as part of Phase 0. Phase 0 code uses Apache-2.0; supplied docs,
third-party datasets and model weights retain their respective rights.

## D005 — Official source check

Read the [official overview](https://bharatgen.hackerearth.com/) and
[Patram model card](https://huggingface.co/bharatgenai/Patram1.5-7B) during this
implementation. The overview confirms Track 3 open-weight use, public repository
and evaluation evidence, a video up to three minutes and a write-up up to two
pages. It lists the event end date as 28 December 2026, and directs participants
to HackerEarth for exact times.

The linked [HackerEarth event](https://www.hackerearth.com/community/challenges/hackathon/bharatgen-hackathon-2026/)
was inaccessible through the available web tool. Exact cutoff/timezone,
registered-team instructions, expanded Track 3 checklist and quantization
restrictions remain unconfirmed. Do not infer a midnight deadline.

The model card gives a gated model with custom code and a tested inference
recipe. It is documentation, not evidence that this machine can run the model.
GPU compatibility, token access and a reviewed immutable revision remain Phase 1
work. No weights were downloaded and no model output is claimed.

## Open decisions / ownership

| Item | Current owner or state | Needed evidence |
| --- | --- | --- |
| Phase 0 implementation | Codex in this workspace | Contract checks and tests |
| Human team / task owners | Not supplied | Named AI/GPU, data/evaluation, engine and product owners; combine roles for solo work |
| Public repository | Local only | Authorized account/remote and publication |
| Competition cutoff | Unconfirmed | Exact registered portal deadline/timezone |
| Track 3 participant checklist | Public overview checked; expanded checklist unconfirmed | Registered instructions |
| Model access | Not checked | Accepted gated terms and read-only token in local/notebook secrets |
| GPU and precision | Not checked | Actual Patram JSON and measured profile |
| Calibration threshold | Intentionally null | Genuine calibration records |
| External dataset permissions | Unverified | License, source IDs, compatible field mapping |

G0 is ready for technical review after local verification, but human team
agreement and the administrative items above must not be marked passed without
evidence. This log records choices; it does not claim participant sign-off.

## D006 — Authorized Phase 1, Google Colab

The user authorized Phase 1 and selected Google Colab. Continue setup without
re-requesting Phase 0 sign-off. Do not rent hardware, buy Colab compute or claim
execution in a disconnected runtime. A plugin-directory lookup found no Colab
execution connector; the user must run the delivered notebook in their session.

Local inspection found Intel HD Graphics 520, no nvidia-smi, no installed
PyTorch/Transformers and no HF_TOKEN. No GPU packages or model weights were
installed locally. The pinned official API metadata reports revision
`02bef1fe7f87ee19288aacca852a7314567e3d96`; source access without a token returned
HTTP 401, so neither custom-source review nor exact processor compatibility is
claimed complete. The notebook fetches that exact source before executing it.

Use a self-contained notebook built from a source whitelist. Default to
persistent Drive checkpoints. Select BF16/FP16 for a suitable 20 GiB+ GPU and
experimental NF4 4-bit on smaller supported GPUs; record actual compute dtype
and precision. Quantization is an engineering experiment, not confirmed Track 3
eligibility. Keep the frozen evaluation config unchanged until real evidence.

## D007 — Phase 1 evidence accepted

The user provided `phase1-evidence.zip`. Independently validated the actual
raw/normalized checkpoints, source and image identities, 27/27 smoke fields,
ten measured profile calls, one warm-up and later zero-call restart replay.
Marked the engineering G1 gate Passed and promoted the observed model revision,
4-bit precision and reviewed custom-code flag into the draft evaluation config.
Retained the earlier replay failure as historical evidence.

Do not treat three setup pages as a held-out benchmark or a reliability gain.
The run records torch.bfloat16 compute on T4; native/emulated execution was not
measured. Preserve that observation rather than silently changing it to FP16.
Do not use the 35.20-second smoke median as a frozen development cost estimate.
Dataset, external permissions, budgets and calibration remain unresolved. Stop
at G1; no Phase 2 benchmark work is implied by an evidence upload.

## D008 — Phase 2 synthetic dataset authorized and frozen

The user explicitly authorized synthetic data generation with separate families
for development, calibration and held-out data. Generated 20/30/50 pages from
2/3/5 exclusive layout families, with ten source profiles per family. Recorded
canonical explicitly-stated-only truth, raw displayed values, answerability,
regions and dependencies in evaluation-only files. Runtime indexes carry only
document IDs, image paths and source hashes. No labels were passed to a model.

Froze the generated sources and template assignment under dataset digest
`2092e58bda2b3b767c20d2ce437abecef2c68bbdcfd8961674b2709329a8ebdd`.
The source generator refuses changes to an existing frozen output; a changed
seed/count/source identity needs a new directory. Kept all generated originals
and evaluation metadata separate from later counterfactual copies.

The requested synthetic foundation is passed. External public sample selection
is deferred, not fabricated or silently counted; the initial twenty-page target
and its permission blocker remain visible. Latin-transliterated Hindi labels
do not establish Devanagari coverage. Absence of a printed value is not proof
that arithmetic cannot derive it. Phase 3 inference is not authorized by the
completion of this generation task alone; stop at the phase boundary.

## D009 — Phase 3 development baseline authorized

The user explicitly requested the Patram baseline on development invoices in
Colab. Prepared a separate six-cell notebook embedding only those twenty frozen
images, runtime indexes, project source, fixed prompt, dependency locks and the
prior model source-review receipt. Calibration/held-out images and all truth/
boxes/dependencies are excluded. Leave the Phase 1 adapter and cache untouched.

Implement safe file ingestion and an auditable normalizer. A field made null by
normalization error is review-required, not a native model null. Do not infer
missing arithmetic values or hide raw parse failures. Score development labels
only in a separate local command after genuine records are returned.

The notebook uses a separate project and Drive run folder and reuses matching
installed dependencies. It requests one warm-up and twenty original-image reads
initially, checkpoints each attempt and verifies zero-call replay. It cannot be
executed by this disconnected local runtime; G3 requires the user's Colab output.
The external-data task remains visible and no full evaluation freeze is implied.

## D010 — Phase 3 development evidence accepted

Received the actual development evidence archive and independently checked all
twenty raw/normalized checkpoints against the frozen development source/labels,
all source/config/prompt bytes, model/runtime identities, input copies, aggregate
costs and zero-call replay. Marked G3 Passed. The run resumed after six documents,
then completed fourteen more; two warm-ups yield twenty-two actual reads total.

The baseline scores 178/180 fields. Preserve both failures: source 03/04/2026 was
resolved to 2026-04-03 despite the declared null-for-ambiguity task. Do not modify
labels, silently correct answers or change the prompt after observing results.
There are no parse failures, eight correct native nulls and no normalization
changes. Median development latency is 40.10 seconds. Keep candidate cost models,
budget and release policy unset until their intended pilot/calibration phase.

This is development evidence only. The verification policy and three operators
are not implemented; no COVER benefit is established. No calibration/held-out
model call was made by this review. Stop at G3 awaiting the next requested phase.

## D011 — Phase 4 guarded constructions, separate from model relations

The user authorized Phase 4. Implemented the three operators against an explicit
validated evidence context. Runtime mode rejects generator boxes; unknown or
incomplete evidence skips. The development diagnostic adapter is labelled
metadata-assisted and cannot load calibration or held-out annotations.

Use conservative complete dependency components: numeric swaps update all six
connected fields consistently, and total drops erase all six fields including
duplicates. DistractorShift changes an independent component and requires a
supported, localized target. Preserve original source bytes; record copies,
binary masks, hashes and per-test relations; refuse conflicting saved artifacts.

The oracle is separate from construction validity and requires actual inference
provenance before scoring. Decimal equality defaults to zero tolerance, explicit
money-only tolerance preserves observed values, and drop requires native nulls.
Agreement is never treated as proof of original correctness or a corrected value.

G4 construction gate passed with 194 CPU tests, 52 valid and eight ineligible
development candidates, plus one separate shared numeric construction. No new
model calls were made. Runtime localization and real follow-up scheduling/pilot
remain Phase 5 work; budgets, threshold and final evaluation remain unset.

## D012 — Phase 5 shared engine, conservative release and bounded Colab pilot

The user authorized the COVER engine and development pilot. Implement utility
per cost over distinct field/relation coverage, deterministic ties, call and
estimated-seconds caps, measured-time feedback, shared full-schema reads and
immutable response caches. Cache identity excludes scheduler budgets; cache hits
still consume the same logical comparison budget and historical measured cost.
Write reservations before attempts and block indeterminate retries. Lock each
run against concurrent spending. Preserve historical reader/source fingerprints.

Expose the full original-extraction-to-decision API and the baseline-reuse path.
Preserve original values; never return a replacement as a correction. Heuristic
priorities are not probabilities. Acceptance requires a matching frozen
calibration-only policy; with no receipt the pilot reviews non-null originals
and abstains on nulls. Do not choose a threshold from development results.

Prepare a small five-page, two-family development pilot covering complete,
repeated total, absent supplier, ambiguous date and scan profiles. Reuse actual
Phase 3 baselines, explicitly include diagnostic source boxes/answerability,
exclude truth values and calibration/held-out pages, and cap follow-ups at two
per page (50s provisional estimate / 100s admission cap). This permits at most
eight follow-ups plus a separately disclosed initial warm-up; transformed costs
remain unmeasured. Final evaluation settings are unchanged.

G5 remains In progress until actual Colab artifacts and zero-call replay pass
independent source, budget, selection and response review. CPU fixtures and plans
do not satisfy the GPU gate. Runtime localization and final calibration remain
pending. No paid hardware was rented and no new local model inference occurred.

## D013 — Uploaded Phase 5 pilot accepted; cross-platform PNG review corrected

Imported the uploaded Phase 5 archive unchanged as data and checked all source,
config, model review/runtime, fixed assets, actual inference envelopes, raw parses,
budgets, rankings, decisions and live/replay aggregates. Eight follow-ups and one
warm-up on T4 match the declared pinned model; all 66 applicable relations pass,
with no budget overrun or inference error. Follow-up median is 43.8539 seconds.
G5 passes for the five-page metadata-assisted development scope only.

Windows/Colab PNG compression differs even at the same Pillow version. Correct
the reviewer to require exact decoded pixels, masks, dimensions, modes and metadata,
then enforce actual archived byte hashes and adopt those identities for replay.
Do not rewrite uploaded artifacts, relax pixel checks or change historical engine
source. Negative tests reject pixel/mask/audit/expectation changes.

All non-null originals remain review (43); two native null originals abstain.
The ambiguous date still yields 2026-04-03 and remains a known unsupported
interpretation. It earns no invariant pass. Agreement is not original correctness;
no reliability gain, calibrated policy or live localization is claimed. Keep final
evaluation settings unchanged and stop before Phase 6 until requested.

## D014 — Calibration collection and prospective operating-point specification

The user authorized Phase 6. Preserve fingerprinted Phase 1–5 source while adding
calibration metrics, a fixed threshold/budget selector, source-reviewed collection
and a new split-isolated Colab notebook. Use all thirty calibration pages; source
boxes/answerability remain explicitly diagnostic and truth values stay local.
Add a distinct runtime practice source with unknown localization and safe review.

Use development-only maximum follow-up time plus 5%, rounded to five seconds,
to obtain a 50-second estimate. Prespecify budgets 0/1/2 and threshold grid before
calibration outputs. Choose using calibration-only empirical risk, coverage and
measured cost; report coverage misses and block freezing if no risk-feasible policy
exists. Preserve undefined metrics and all parse failures. No population guarantee
is implied by the empirical cap or document bootstrap.

G6 stays In progress pending actual Colab collection/replay/practice, independent
review, selection and committed source/configuration freeze. No final threshold,
held-out result or frozen final.yaml is created during setup.

## D015 — Reviewed calibration and bounded synthetic freeze

The returned actual run passes source/model/runtime, image/mask, cache, budget
and replay checks. Account for 86 reads: thirty baselines, 54 follow-ups, practice
and warm-up. Open calibration labels only after verifying collection; apply the
prespecified grid and objective without tuning source/prompt/risk features.

Select threshold 0.25 and one follow-up/50s: 84.44% calibration coverage, zero
observed accepted errors. All four original errors are withheld by diagnostic
answerability/localization, not failed transformations. No runtime/causal gain
or statistical guarantee is inferred. Source commit is
b457273fbd1565a585b92ddb291257aac1580d12, with separate frozen config/policy/hash
artifacts. External pages remain deferred and count zero. Live practice verifies
unknown-localization safe fallback. G6 passes for this scope; stop before Phase 7.

## D016 — Frozen held-out comparisons, additive protocol before inference

The user authorized Phase 7. Preserve all Phase 6 hash-bound source/config/policy
bytes. Add a held-out-only collector and explicit comparison supplement before
any actual final response. Package fifty images/five families and diagnostic
regions/answerability, excluding truth values. Commit the new protocol/source
before the Colab handoff. Do not tune the threshold, budget, prompts or heuristics.

Collect six methods with a shared actual-read cache. COVER/fixed/random use the
frozen one-read/50s cap and release policy. Exhaustive collects all eligible image
groups at separately reported cost; self-check adds one schema reread with the
unverified original answer. Vanilla/self-check release their own non-null reader
values without a calibrated verification claim. Self-check's original-answer
flagging/rejection metrics are not directly comparable and remain undefined.

Report physical unique read cost separately from per-method historical cost.
No-test selective is included; nonadaptive priority is identical at max_tests=1;
do not fabricate repeated per-field reads. Lock all added method/scoring rules
before final outputs, keep errors/native nulls and full denominators, and score
locally only after provenance/replay checks. Descriptive curves cannot retune the
frozen operating point. G7 remains pending real Colab outputs and final review.

## D017 — Submission overview now; final results remain pending

The user requested an approach/sample-results webpage for immediate submission
preparation, to be updated after final evaluation. Build a standalone static page
in app/ using actual accepted Phase 5 sample records/images and Phase 6 calibration
receipts. Label replay, calibration and the metadata-assisted scope explicitly.
Keep final held-out scores pending and provide an update command accepting only
complete reviewed Phase 7 metrics with the matching protocol hash. Do not create
a fake live upload/inference flow or imply a completed final benchmark. This is
an authorized presentation increment, not completion of the live Phase 8 product.
