# Phase 3 — development Patram baseline

**G3 passed on the uploaded twenty-page development run.** Independently verified
the actual checkpoints and zero-call replay, then scored 178/180 normalized
fields (98.89%) with no parse failures. Both errors are ambiguous-date assumptions.
See `PHASE3_BASELINE_REVIEW.md` for provenance, costs, preserved failures and limits.
The instructions below reproduce the baseline; new runs need their own evidence.

## Run in Colab

1. Open `notebooks/phase3_colab.ipynb` through Colab's **File → Upload notebook**.
   Use a Python 3.12/3.13 NVIDIA GPU runtime. Your existing T4 configuration is
   suitable for the previously demonstrated partial 4-bit setup.
2. Enable this notebook's access to the existing `HF_TOKEN` in Colab Secrets.
   No token is embedded or needs to be shared in chat.
3. Run the six numbered cells individually. Cell 1 restores a separate project
   folder, `/content/doppelganger-cover-phase3`. The prior project is untouched.
   Cell 2 checks installed pinned dependencies and skips installation when they
   match. Follow any Colab-requested session restart, then rerun cells 1–3.
4. Cell 3 mounts Drive, verifies all twenty frozen development image hashes, and
   matches the pinned model source against the exact Phase 1 review receipt.
   No second manual review is inferred or requested for identical reviewed code;
   any source difference blocks model execution and requires a new review.
5. Cell 4 runs one warm-up plus twenty original-image reads initially. The
   expected Drive directory is
   `MyDrive/DoppelgangerCOVER/phase3-dev-baseline-v1/`. Every attempt checkpoints
   immediately. Parse failures are preserved and counted; execution failures
   stop the remaining batch. Reruns reuse completed checkpoints.
6. Cell 5 performs a zero-call replay in a fresh worker process. It must preserve
   the same raw responses and normalized predictions. This phase does not need
   another mandatory notebook restart; after a restart, rerun cells 1–3 and 5.
7. Cell 6 downloads `phase3-development-evidence.zip`. Return that archive for
   independent verification and development-label scoring. It is also useful
   after an incomplete run, so completed expensive work is retained.

The notebook embeds **only twenty development images** and their runtime index,
plus project code, prompt, dependency locks and provenance. There are no labels,
boxes, dependencies, calibration images or held-out images. No dataset ZIP needs
to be uploaded separately. Do not use the full Phase 2 archive as runtime input.

The builder can also recover those frozen image bytes from the tracked notebook
when the ignored generated-data directory is absent, validating every byte hash.
CPU tests use temporary copies, so a clean checkout does not need to regenerate
the same source images on a different operating system to test the baseline.

## Inference and cost

The model revision is `02bef1fe7f87ee19288aacca852a7314567e3d96`, with explicit
4-bit language layers and floating-point vision tower, adapter and output head.
The reviewed adapter and fixed `prompts/invoice.v1.txt` are unchanged. The T4
Phase 1 record reports torch.bfloat16 compute; actual Phase 3 compute dtype is
recorded on load, not silently relabelled FP16.

Generation is greedy, seeded, capped at 512 new tokens and has a soft 180-second
generation limit. The notebook has an outer 90-minute worker-process timeout.
The soft bound cannot interrupt a stuck CUDA kernel. Twenty baseline reads at
the previous 35.2-second smoke median would take about twelve minutes plus
warm-up/loading, but new layouts may take longer. No paid compute is purchased
and no counterfactual test or follow-up prompt is run in this baseline.

## Ingestion and normalization

`src/ingest.py` checks bytes and actual file format, compressed image validity,
single-frame PNG/JPEG, pixel count and immutable source/image hashes. It copies
input bytes into a content-addressed run folder without changing originals.
The development manifest restricts this batch to exactly the twenty known source
images; altered files, path traversal, duplicate IDs/hashes and extra runtime
metadata are rejected before loading the model.

Optional PDF support rasterizes exactly one unencrypted page at 150 DPI through
PyMuPDF, preserving the original hash separately from the raster hash. It never
extracts PDF text or performs OCR. Install `requirements-pdf.txt` for this
separately licensed optional backend. The PNG-only Colab baseline does not
install or require it. Raster dimensions are checked before rendering.

`src/normalization.py` requires one JSON object with exactly the nine invoice
keys. It rejects duplicate/missing/extra keys, prose, code fences and nonfinite
JSON. It uses Decimal directly for JSON decimal numbers, avoiding binary float
conversion. Known currency prefixes, valid Indian/western grouping, percentage
suffixes and unambiguous dates are normalized with explicit before/after actions.
No missing field is inserted; no arithmetic value or presumed tax rate is inferred.

A malformed field becomes null in the canonical output **with a field error and
its original value retained**. An ambiguous date is marked `AMBIGUOUS_DATE` for
review. Those nulls are not native model abstentions: `native_null_fields` lists
only fields where the model's JSON explicitly contained null. Unsupported model
JSON preserves the full raw response and an INVALID_JSON status, without inventing
a normalized answer. The Phase 1 parser and cache format are unchanged.

## Checkpoints and outputs

- `request.json`: development dataset/source/prompt/config identities and exact inputs.
- `runtime.json`, `sessions/`: actual GPU, precision, environment, load time and session IDs.
- `source_manifest.json`, `source_review.json`: matched pinned custom-code inventory/review.
- `inputs/`: unchanged source-image copies, keyed by content hash.
- `warmup/`: separately recorded non-evaluation warm-up calls.
- `records/`: immutable per-document actual raw responses, normalization audits and timings.
- `dev_baseline.jsonl`: ordered per-document baseline export, including failures.
- `baseline_summary.json`: attempted counts, null/error counts and measured costs; no accuracy claim.
- `replay_summary.json`, `replay/`: zero-new-call replay and source record IDs.
- `last_error.json`: sanitized failure details when a worker cannot complete.

Cache keys bind source/request/runtime/document/image/slot identities. Payload
digests and re-parsing validate cached normalization; changed code, input or
prompt cannot silently reuse a previous run. Partial resume requires the same
software/GPU/precision; historical complete replay does not load a model or need
a GPU. The new notebook refuses to overwrite modified embedded files rather
than restoring an older adapter over a live patch.

This is an extraction baseline, not calibrated selective release. No field is
presented as verified or accepted by COVER. Null normalization does not imply
native abstention, and valid JSON is not proof that an answer matches the page.

## Independent local scoring after the run

After importing the returned archive into an ignored results directory:

```powershell
python -m scripts.evaluate_development --run-dir results/<import>/run --output results/dev_baseline_review.json
```

The scorer independently checks model/source/prompt/image/cache identities and
replay before joining the **development-only** truth locally. It reports 180
field decisions, normalized exact match, parse failures, native nulls, required
normalization review, absent-field non-null outputs and measured costs. Invalid
JSON documents stay in the accuracy denominator and earn no correct fields;
unknown hallucination outcomes from invalid JSON are reported outside the
parseable-response hallucination denominator. Undefined rates are null.

Neither the scorer nor labels are bundled into the Colab reading path. No
calibration threshold, held-out tuning, comparative COVER metric or improvement
claim is produced by this phase. G3 remains pending until genuine twenty-page
baseline and zero-call replay artifacts are returned and reviewed.

## CPU verification

```powershell
python -m pytest tests/test_baseline.py -q
python -m scripts.build_baseline_colab
```

Tests cover safe ingestion, optional one-page PDF rasterization, precise currency
normalization, date ambiguity, strict schema handling, field-review versus native
null semantics, immutable caches, development-only bundle contents, code-cell
syntax and an entire temporary baseline/replay round trip. Test doubles exist
only inside temporary tests and never count as actual model evidence.
Four hand-checked scorer cases verify native nulls, invalid values, ambiguous
dates and invalid JSON denominators. Final full CPU suite: **170 passed**;
42 tests specifically cover the Phase 3 handoff and scoring contracts.
