# Phase 5 — COVER engine and development pilot

**G5 passed for the reviewed metadata-assisted development pilot.** The engine now
selects eligible edits by utility per cost, caps follow-up reads and estimated
seconds, shares each selected response across fields, and preserves original
values in explained field decisions. The uploaded actual run has eight follow-ups,
66 passing relations, no overruns and verified zero-call replay. See
[the independent pilot review](PHASE5_PILOT_REVIEW.md). No new Patram calls ran
locally during that review.

## Run the Colab pilot

1. Upload [phase5_colab.ipynb](../notebooks/phase5_colab.ipynb) through Colab's
   **File → Upload notebook**. Select a T4 GPU with Python 3.12 or 3.13.
2. Reuse the `HF_TOKEN` Colab secret and enable this notebook's access. Keep the
   token in Secrets. The pinned model source is matched against the prior review.
3. Run the eight numbered code cells individually, in order. Cell 3 constructs
   candidates without inference. Cell 5 runs the actual selected follow-ups;
   cell 6 verifies zero-call replay. Cell 7 displays sources and actual outcomes.
4. Download `phase5-development-evidence.zip` from cell 8 and return it for
   independent review. Export even after a partial/error run to preserve evidence.

The notebook embeds all required project code, five original development images,
their actual reviewed Phase 3 baseline records and explicitly diagnostic evidence
contexts. It requires no GitHub checkout or additional source ZIP. It uses separate
`/content/doppelganger-cover-phase5` and
`MyDrive/DoppelgangerCOVER/phase5-dev-pilot-v1` directories.

The five pages span both development families: complete invoice, repeated total,
absent supplier, ambiguous date and mild scan. The fixed manifest binds every
source, baseline record and evidence file. Calibration/held-out pages and truth
values are excluded. **Generator-derived boxes and answerability are included and
labelled metadata-assisted diagnostic inputs.** This is not a runtime localization
or unseen-document result.

Original predictions are reused without new baseline inference. Initially there
are eleven valid candidates and four skips: three scan-surface skips and one
absent supplier edit. The scan has no eligible follow-ups. The initial run requests
at most eight follow-up calls plus one separately recorded warm-up, approximately
six minutes of generation if calls resemble the earlier 40-second median, plus
loading/download. The reviewed run measured a 43.85-second follow-up median;
other inputs and runtimes remain unmeasured. Each resumed model load adds
a separately disclosed warm-up. Nothing purchases compute.

## Scheduling and budget semantics

The pilot uses provisional estimates of 50 seconds per selected image, a
100-second admission budget, and at most two follow-up images per invoice. These
are engineering settings in `configs/phase5-pilot.json`, not calibrated defaults;
`configs/eval.yaml` remains unchanged.

For each step, rank the remaining groups of identical transformed images by:

```text
sum(importance[field] * risk[field] for uncovered field/relation pairs)
-------------------------------------------------------------------
                  estimated_seconds + 0.000001
```

Eligible utility is one; ineligible utility is zero. Importance is two for total,
tax rate and tax amount, one otherwise. Tie-break by test ID then image SHA.
Selection uses only original predictions, validated evidence, past selected
outcomes and declared costs. It cannot inspect unselected cached responses.

Admission requires both a remaining call slot and
`max(estimated_seconds_charged, measured_seconds) + next_estimate <= seconds_cap`.
Each unique selected image consumes one slot, including failed calls and cache
hits. Identical-image candidates share one read and evaluate all their relations.
Deduplicated field/relation pairs earn coverage only for a valid executed pass or
failure. Parse/timeout errors earn no coverage and stop further calls. A relation
failure increases field risk, remains sticky, and may guide subsequent selection;
it does not silently turn into a pass.

The original extraction, model loading and warm-ups are outside the follow-up
cap and reported separately. Measured costs include the complete reader call,
not GPU-kernel-only time. An in-flight call can exceed its estimate; the ledger
records the actual overrun and stops additional calls. This is an admission
budget with overrun disclosure, not a promise of hard cancellation at 100 seconds.

## Shared inference, checkpoints and recovery

`src/shared_inference.py` keys immutable responses by image SHA, prompt SHA,
generation/model configuration, reviewed reader fingerprint and runtime identity.
Scheduler budget settings do not change an otherwise identical read key.
Each response retains actual raw text, independently reproducible normalization,
latency, error/timeout state and a unique inference record ID. Source/image/mask
hashes are checked before use. Changed payloads, parses or identities are rejected.

Before each selected call, the engine writes a reservation to a checksummed
per-document journal. Resume replays selection deterministically and charges the
same logical budget and historical cost for cached reads; only newly incurred
calls are zero on replay. A response saved before a crash can be recovered without
repeating inference. A reserved attempt without a saved response is indeterminate
and blocks automatic retry. Single-worker locks prevent concurrent budget spend.
An interrupted process can leave a lock: preserve/export the run and inspect the
owner before recovery. Do not delete journals or inference records to resume.

Changed code, inputs, costs, policy or budget require a new run directory. Artifact
locations are excluded from semantic request identity so an independent review
can move copies while checking their bytes. Existing Phase 1/3 source fingerprints,
baseline records and frozen dataset are preserved.

## Risk and release policy

`heuristic.v1` starts at 0.5 and raises priorities for normalization actions (0.6),
declared arithmetic disagreements (0.8), unverified localization (0.85), null or
unsupported evidence (0.9), and parse/field errors (1.0). Scores are maxima across
applicable features. Each distinct passing field/relation halves the priority,
with floor 0.05. A failed relation fixes its field score at 1.0. Scores are
transparent priorities, not estimated error probabilities.

`src/policy.py` supports accept/review/abstain. Acceptance needs a frozen
calibration-only receipt matching the inference identity, supported validated
evidence, at least one passing relation, no failed relation or fatal job error,
and risk at or below its threshold. Accepted values are always the original
normalized values; a counterfactual never replaces an answer.

The development pilot supplies no calibrated receipt. Therefore non-null values
remain **review**, and null/invalid normalized values **abstain**. Agreement alone
does not prove correctness. Phase 6 must produce and verify the calibration receipt
before enabling threshold-based release.

## API and audit artifacts

- `verify_document(...)`: original extraction through shared inference, candidate
  construction, budgeted verification and decisions. The baseline call is separate
  from the follow-up cap, with its own durable reservation and cost record.
- `run_cover(...)`: the same scheduler and decision path for a previously recorded
  actual baseline, as used by this pilot.
- `candidate_pool(...)`: the fixed ValueSwap ID, EvidenceDrop numeric component,
  and independent supplier DistractorShift pool. Runtime callers must supply a
  validated evidence context; unknown regions skip safely.

Results use `cover.audit.v1`: original record/raw/normalized values; nine validated
`FieldDecision` records with computed released values; candidate skips; selection
rankings; coverage; read IDs; actual oracle outcomes; errors and stop reason; and
the budget ledger. This version retains the Phase 4 Decimal oracle records instead
of forcing numeric equality into the older exact-string `Relation` contract.
It does not claim to be the older `VerificationResult` serialization.

The Drive run contains `pilot_request.json`, `pilot_runtime.json`, `sessions/`,
`warmup/`, immutable `records/`, `copies/` with masks/audits, durable `journals/`,
per-invoice `documents/`, and live/replay summaries. Secrets and weights are excluded
from the export. Partial errors remain in `last_error.json` as history.

## Local checks and independent review

```powershell
python -m scripts.build_cover_colab
python -m scripts.cover_pilot --mode plan --run-dir results/phase5-plan-check
python -m pytest -q
```

The builder can recover the five fixed assets from the tracked notebook on a
clean checkout; it does not need the ignored original evidence archive or complete
dataset. CPU unit readers exercise inference control flow only and never count as
Patram evidence. Local live preflight correctly blocks on NO_GPU and missing token
before model download/load.

After importing the returned ZIP as data, the trusted local reviewer can run:

```powershell
python -m scripts.review_cover_pilot --evidence-root results/phase5-colab-import/RUN
```

The reviewer compares archived source/assets to trusted local bytes, checks the
reviewed model/runtime/load evidence, reconstructs guarded candidates, replays
selection from selected genuine records only, and compares relations, decisions,
counts, costs and zero-call replay. It does not execute uploaded Python files.
The uploaded Colab run passed cross-environment review. PNG encoding differs
across Windows/Linux; the reviewer checks exact decoded pixels and metadata,
enforces actual archived byte hashes and replays with those identities.

**G5 passed for the uploaded diagnostic pilot.** New runs need their own evidence
checks. Runtime localization, calibration, default-budget selection and held-out
gains remain outside this phase's evidence. No later phase was started.
