# Doppelgänger + COVER

[Public demo](https://doppelganger-cover-patram.talentedball256.chatgpt.site) ·
[Two-minute video](https://doppelganger-cover-patram.talentedball256.chatgpt.site/video.html) ·
[GitHub repository](https://github.com/rahulcse129/doppelganger-cover)

A reliability firewall for single-page invoice extraction with **Patram 1.5**.
COVER (Cost-Optimized Verification through Evidence Reuse) will select valid
counterfactual tests within a follow-up inference budget, reuse each image read
across fields, and release only original values allowed by a calibrated policy.

A [submission overview webpage](app/index.html) now explains the approach and
shows genuine recorded examples plus clearly labelled calibration results.
Held-out results remain pending. Open the file directly, or serve app/ using
`python -m http.server 8765 --bind 127.0.0.1 --directory app`.

**Current state: Phase 7 held-out collection setup ready; actual results pending.**
Use [phase7_colab.ipynb](notebooks/phase7_colab.ipynb) with the frozen T4/Python
environment and HF_TOKEN secret. Run seven cells individually and return the
evidence ZIP. All six methods require roughly three hours plus loading, with
resumable checkpoints and shared reads. See [the final-run guide](docs/PHASE7.md).
No held-out metrics have been computed or used to retune the freeze.

Phase 6 passed for the metadata-assisted synthetic experiment.
Reviewed thirty calibration pages and the separate live practice input, verified
zero-call replay, and froze **one follow-up / 50 seconds / threshold 0.25**.
Calibration coverage is 228/270 (84.44%) with zero observed accepted errors.
Known metadata guards withhold all four original errors; passing transformations
did not discover them. These are calibration scores, not held-out/runtime gains.
See [the calibration review](docs/PHASE6_CALIBRATION_REVIEW.md) and
[frozen configuration](configs/final.yaml). Phase 7 final evaluation is next.

Phase 5 development pilot passed independent evidence review.
Eight actual Patram follow-ups satisfy all 66 tested relations, with no budget
overruns and a 43.85-second median. Replay makes zero new calls. Original values
are preserved: 43 fields remain review and two abstain while calibration is
pending. See [the pilot review](docs/PHASE5_PILOT_REVIEW.md) and
[run guide](docs/PHASE5.md). This five-page result is explicitly metadata-assisted;
it does not establish runtime localization or a reliability improvement.

Phase 4 operator construction gate passed. ValueSwap,
EvidenceDrop and DistractorShift now produce audited test copies with dependency
guards, immutable source checks and a separate relation oracle. All 194 CPU tests
pass; development diagnostics produced 52 valid edits and eight skips, with no
new model calls. See [the operator guide](docs/PHASE4.md) and
[labelled preview](docs/phase4-operators-preview.png). Actual follow-up inference
is now verified in the Phase 5 diagnostic pilot; runtime localization is pending.

Phase 3 development baseline passed independent evidence review.
The twenty invoices score 178/180 normalized fields (98.89%), with zero parse
failures and a 40.10-second median call. Both errors are unsupported assumptions
about ambiguous dates; the original failures are retained. Replay reused every
record without a new call. See [the baseline review](docs/PHASE3_BASELINE_REVIEW.md).
The [development notebook](notebooks/phase3_colab.ipynb) remains available for
reproduction; it includes no labels, calibration pages or held-out pages.

Phase 2 synthetic dataset is generated and validated. There are
100 frozen pages in ten family-isolated layouts: 20 development, 30 calibration
and 50 held-out. See [the dataset guide](docs/PHASE2.md) and
[layout preview](docs/phase2-layout-preview.png). Actual development predictions
are now imported; calibration and held-out inference remain future work.

Phase 1 GPU proof passed on uploaded Colab evidence. Patram
ran on a Tesla T4 using partial 4-bit quantization: three smoke pages matched all
27 fields, ten timing calls had a 35.20-second median, and restart replay issued
zero new calls. See [the evidence review](docs/PHASE1_EVIDENCE_REVIEW.md).
Raw records are imported into the ignored results directory. Held-out evaluation,
calibration, held-out evaluation and a working UI remain pending; numerical
improvement targets remain proposals. The external public-document sample is pending.

## Run Phase 1 in Google Colab

Open [the Colab notebook](notebooks/phase1_colab.ipynb) using Colab's
**File → Upload notebook**. Select a Python 3.12 or 3.13 GPU runtime, accept the model's
gated access terms, and add a read-only `HF_TOKEN` in Colab Secrets. The notebook
embeds the exact runtime source; no public repo or second upload is needed.

Follow the cells to inspect the pinned custom code, run three synthetic invoices
and ten warmed profile calls, restart the Python session, and verify zero-call
replay. Checkpoints default to a dedicated Google Drive folder. The notebook
does not purchase compute. On a T4 it attempts experimental NF4 4-bit loading;
compatibility is demonstrated for the reviewed smoke run; competition precision
restrictions remain unconfirmed.

See [the Phase 1 runbook](docs/PHASE1.md) for exact steps, artifact descriptions
and current limits. Phase 1's actual inference, manual output inspection and
restart/replay evidence have been reviewed for the uploaded run. New runs still
need their own checks.

The source specifications are
[the phase-wise plan](Doppelganger_COVER_Phasewise_Build_Plan.docx) and
[the technical playbook](Doppelganger_COVER_Build_Playbook.docx). Work follows
their instruction to implement one phase at a time and stop at its exit gate.
See [phase status](docs/PHASE_STATUS.md) for evidence and unresolved items.

## Run the CPU foundation

Use Python 3.11–3.13. From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m scripts.check_contracts
.venv\Scripts\python -m pytest
```

On Linux/macOS, use `.venv/bin/python` in place of `.venv\Scripts\python`.
Commands do not require a GPU, token, model download or external service.
An editable package install is optional: `python -m pip install -e ".[dev]"`.
Dependencies are directly pinned; a fully resolved GPU environment is a Phase 1
deliverable, not an implied working installation.

To regenerate machine-readable schemas:

```powershell
python -m scripts.check_contracts --export-schemas docs/schemas
```

The checker validates the draft and examples and prints the remaining frozen
evaluation prerequisites. `--require-frozen` exits with status 1 until those
prerequisites are configured. This is a contract check, not an evaluation run.

## Stable contracts

- Schema ID: `invoice.single_line.v1`. The nine required keys are invoice number,
  invoice date, supplier, quantity, unit rate, subtotal, tax rate, tax amount and
  total. Every key allows explicit `null`; omitted keys are invalid.
- Monetary values use `Decimal` and JSON decimal strings. `"0.00"` is a value;
  `null` is unsupported information. Tax rate uses percentage points (`"18"`).
- Dates require unambiguous `YYYY-MM-DD`. Raw source formatting and ambiguity
  are recorded separately; the Phase 3 parser will perform normalization.
- `accepted` releases the original normalized value; `review` preserves it but
  releases null; `abstain` records no normalized answer and releases null.
- Runtime evidence and metadata-assisted diagnostics are explicitly separated.
  Gold values and generator boxes are never hidden runtime inputs.
- Live and replay records require a pinned model commit and prompt/config hashes.
  Replay must reference genuine saved output. Example JSON is hand-authored
  contract data and is not a Patram response.

See [contract details](docs/CONTRACTS.md), [examples](examples/README.md), and
[src/schema.py](src/schema.py). The canonical result schema describes a completed
job; the asynchronous API will be implemented against it in a later phase.

## Repository map

| Path | Purpose / phase |
| --- | --- |
| `src/schema.py`, `src/config.py` | Canonical invoice/audit and experiment contracts, Phase 0 |
| `configs/eval.yaml` | Draft methods, dataset split policy, budget and proposed targets |
| `scripts/check_contracts.py` | Offline validation and JSON Schema export |
| `src/patram.py`, `notebooks/` | GPU proof and model adapter, Phases 1/3 |
| `src/ingest.py` | Safe single-page ingestion and source hash, Phase 3 |
| `data/`, `scripts/` | Seeded generation and family-isolated splits, Phase 2 |
| `src/operators/`, `src/oracle.py` | Valid transformations and relation checking, Phase 4 |
| `src/evidence.py` | Validated evidence and dependency context, Phase 4 |
| `src/risk.py`, `src/cover.py`, `src/policy.py`, `src/shared_inference.py` | Budgeted scheduler, shared inference and conservative release, Phase 5 |
| `scripts/cover_pilot.py`, `notebooks/phase5_colab.ipynb` | Five-page diagnostic development pilot; uploaded actual outputs reviewed |
| `tests/` | Contract tests now; engine and metric tests in their implementation phases |
| `results/`, `app/` | Genuine evaluation artifacts and minimal demo, Phases 6–8 |
| `docs/` | Decisions, task status, contracts and submission checklist |

The reader, operators and COVER engine are implemented. Other future modules are
explicitly marked placeholders. A held-out evaluation command is not implemented.

## Evaluation commitments

The draft [configuration](configs/eval.yaml) defines 20 development, 30
calibration and 50 held-out synthetic pages, with a proposed 20-page external
check subject to source permissions and task compatibility. Template families
must be disjoint. Counts can change before freezing if GPU measurements require
it. Source values and all derivatives stay in the parent split.

Compare vanilla, self-check, seeded random, fixed order, exhaustive and COVER.
Use the same eligible candidates, model, schema and release policy where
applicable; disclose the extra cost of self-check and exhaustive runs. Report
accepted/all fields, incorrect accepted/accepted, incorrect accepted/all fields,
error detection recall, false rejection, absent-field hallucination and measured
cost. Undefined denominators produce null, not a fabricated zero.

The release threshold remains null until calibration. Model revision and working
precision reflect the verified Phase 1 run; candidate timing estimates still
need development measurements. See
[the evaluation contract](docs/EVALUATION.md) for denominators and freeze rules.

## Development and permissions

`main` is the integration branch; use `phase/<number>-<topic>` for reviewable
phase changes. Do not commit tokens, private uploads, model weights or generated
cache files. `.env.example` documents local environment variable names.
Public hosting and publication are not configured by local repository setup.

Use synthetic, appropriately licensed public or explicitly permitted data.
Exclude real Aadhaar, PAN, bank and medical records. Do not substitute another
reader for Patram, train full model weights, or present mocks as measured results.
The product assesses reading faithfulness, not document authenticity or tax
compliance. Human hardware access, team ownership and submission responsibilities
remain recorded as unresolved rather than guessed.

## Official references

- [Competition requirements](https://bharatgen.hackerearth.com/): Track 3 uses
  Patram open weights; submission requires public code, reproducible evaluation,
  a video of at most three minutes and a write-up of at most two pages.
- [Patram model card](https://huggingface.co/bharatgenai/Patram1.5-7B): gated
  access, Apache-2.0, custom code and official inference recipe. Recheck and pin
  the actual revision in Phase 1.
- [HackerEarth event](https://www.hackerearth.com/community/challenges/hackathon/bharatgen-hackathon-2026/):
  verify the exact cutoff and registered participant checklist directly. The
  public overview lists 28 December 2026 as the final date; an exact time is not
  confirmed in this repository.

Implementation code is licensed under Apache-2.0; third-party model weights,
data and supplied planning documents retain their respective rights.
