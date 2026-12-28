# Phase 1 — Colab GPU proof

**G1 passed on the user's uploaded Colab evidence.** Actual Patram inference ran
on a Tesla T4 with partial 4-bit weights; three smoke pages match all 27 fields,
ten measured calls have a 35.20-second median, and restart replay used zero new
calls. See `PHASE1_EVIDENCE_REVIEW.md`. This workspace remains CPU-only; the
delivered notebook has no embedded outputs, and raw uploaded evidence is stored
under the ignored results directory.

## Start the notebook

1. Open [Google Colab](https://colab.research.google.com/), choose **File → Upload
   notebook**, and select `notebooks/phase1_colab.ipynb` from this project.
2. Select a Python 3.12 or 3.13 NVIDIA GPU runtime. Separate locks target Linux
   x86_64 for each supported version, using matching package pins. Hardware
   assignment is subject to Colab availability; no paid upgrade is
   authorized or required by the notebook itself.
3. Accept the gated access terms on the [official Patram model page](https://huggingface.co/bharatgenai/Patram1.5-7B).
   Add a read-only `HF_TOKEN` in Colab's Secrets panel and grant this notebook
   access. Never paste it in chat, source code or notebook output.
4. Follow sections 1–6 to check hardware, install the resolved environment,
   configure a dedicated Drive checkpoint folder, and inspect the pinned source.
   The notebook embeds the runtime source; no separate upload or GitHub repo is
   needed. If installation requests a session restart, rerun section 1, then
   continue at section 4 without reinstalling.
5. Review the custom `.py` files listed in the source manifest, including the
   official inference example and processor. Compare its image preparation and
   generation API with `src/patram.py`. The user's uploaded Python archive has
   now been reviewed and the adapter aligned with that exact example. See
   `docs/PATRAM_SOURCE_REVIEW.md` and its hash-checking installer for an existing
   session. If source differs, stop for a new review. Static API alignment is
   not a GPU execution result. Acknowledge review in the designated cell.
6. Run sections 7–10 to render three synthetic invoices, warm up once, run three
   schema extractions and ten profile calls, then inspect all source/output pairs.
   The third invoice has no date, quantity, unit rate, subtotal or tax fields;
   confirm null behavior. Labels never enter the model prompt or reader.
7. Restart the Python session and rerun sections 1, 4 and 7. Run section 11 for
   offline replay. It requires a changed notebook-session identifier and a new
   process; no model is loaded and no new inference call is made. A deleted VM
   needs dependency installation again; Drive checkpoints survive VM deletion.
8. Download `phase1-evidence.zip` from section 12, including for incomplete runs.
   Return it to the project so genuine outputs can be inspected and gate status
   updated. Do not advance to evaluation on the strength of setup tests.

## Precision, costs and bounds

The official loading classes are `AutoProcessor` and
`AutoModelForImageTextToText`; weights and custom code use the exact commit
`02bef1fe7f87ee19288aacca852a7314567e3d96`, as returned by the official model API
at setup time. Source is downloaded and reviewed before weight loading. A review
receipt binds the revision and source/config hashes. External custom-code
repositories in `auto_map` are rejected pending a separate review.

The model card's tested pair is torch 2.10.0 / Transformers 4.57.6. The complete
53-package Colab graph is resolved in `requirements-colab.lock.txt` (3.12) and
`requirements-colab-py313.lock.txt` (3.13). The Python 3.13 graph was checked using
the original pins as constraints with binary wheels required; no package pin
changes were necessary. This is dependency resolution, not proof of successful
CUDA installation. The environment
record captures installed package versions, Python, GPU, CUDA and driver details.
GPU dependencies are intentionally not installed on this CPU-only machine.

`precision=auto` selects BF16 when the GPU supports it and has at least 20 GiB;
otherwise FP16 on a sufficiently large GPU, or experimental bitsandbytes NF4
4-bit below 20 GiB. Vision tower, adapter and output head stay floating point;
the vision patch projection must not be packed into integer weights because
the model uses its weight dtype to cast image inputs. The 4-bit path requires at
least 12 GiB for this experiment,
which is an eligibility guard, not a memory guarantee. Its compute dtype is BF16
when supported and FP16 otherwise. No CPU offload, model substitution, training
or implicit sharding is performed. Out-of-memory or unsupported custom operations
are real blockers. Check quantization restrictions with organizers separately.

The initial run requests 14 reads: one warm-up, three smoke and ten profile calls
cycling over the three setup images. Repeated profile slots have distinct keys
so ten actual calls are measured rather than ten cache lookups. A fresh partial
run warms up again before its remaining calls. Profile timing excludes model
download/load and warm-up. Reports separate synchronized end-to-end wall time
from generation wall time; neither is a hardware kernel-utilization measurement.

Generation uses greedy decoding, a fixed seed, token cap and a soft `max_time`
bound. That bound stops at a generation boundary, not inside a stuck CUDA kernel.
The notebook enforces an outer 90-minute worker-process limit including download
and load. This Phase 1 setup is not a production request timeout implementation.

## Artifact and cache contract

| Artifact | Contents |
| --- | --- |
| `environment_preflight.json` | GPU/storage, dependency versions, token-presence flag only |
| `source_manifest.json`, `source_review.json` | Exact pinned source inventory and operator review receipt |
| `run_config.json` | Prompt/source/image hashes and immutable request configuration |
| `runtime.json`, `sessions/` | GPU/precision/environment identity, load time and session IDs |
| `records/<key>.json` | Actual raw text, normalized output or error, timing, memory and output digest |
| `gpu_profile.json` | Counts, warmed timing summary, smoke comparisons and remaining review requirements |
| `manual_review.json` | Human review of the exact source/output record IDs |
| `restart_check.json`, `resume/` | Changed notebook session and zero-call genuine checkpoint replay |
| `g1_gate.json` | Authoritative Phase 1 gate check; blocks missing evidence |

Each call checkpoints immediately, including invalid JSON. The parser rejects
prose, code fences, duplicate keys, missing keys and unsafe numeric coercion; it
does not invent or repair a response. Error records preserve raw output and null
normalized values. Profiling stops if the smoke stage has invalid output.

Cache keys include image, prompt, revision/config, adapter source, runtime and
call slot. Changed source/config/images require a new run directory. Cache
records are immutable and their digests/identities are validated on replay.
Hash checks detect accidental changes; they do not independently authenticate an
author's claim that a record is genuine. Genuine evidence comes from the real
model execution and its reviewed provenance. Invented CPU-test fixtures never
count toward G1.

The setup labels and smoke comparisons are diagnostics on three fixed pages,
not MorphBench-India, held-out results, confidence intervals or COVER gains.
The final evaluation threshold and `configs/eval.yaml` remain unchanged.

## Local tools

```powershell
# CPU preflight; exits 1 on this machine because GPU/access are unavailable.
python -m scripts.patram_preflight --output results/phase1-local/preflight.json

# Three deterministic permitted setup pages, without model inference.
python -m scripts.prepare_smoke

# Rebuild the self-contained notebook after maintained source edits.
python -m scripts.build_colab

# Meaningful CPU contracts and notebook/cache tests.
python -m pytest -q
```

The Colab notebook uses `python -m scripts.phase1_infer` for actual execution and
the same command with `--replay-only` for saved genuine outputs. The gate checker
is `python -m scripts.check_phase1 --run-dir <actual-run-directory>`.

## Sources and unresolved work

- [Official model card](https://huggingface.co/bharatgenai/Patram1.5-7B): model
  loading classes, tested dependency pair, gated terms and greedy decoding.
- [Official model API metadata](https://huggingface.co/api/models/bharatgenai/Patram1.5-7B):
  the immutable revision used by this setup and repository file inventory.
- [Colab FAQ](https://research.google.com/colaboratory/faq.html): variable GPU
  availability, session lifetime and checkpoint/Drive behavior.

The original GPU/access/source-review blockers are resolved for the uploaded
Colab run. Genuine extraction, profiling and manual/restart evidence passed
independent local review. Phase 2 data generation and subsequent calibration
remain future work. The local machine has not downloaded weights or rented GPU
time; the measured results come from the user's provided Colab records.
