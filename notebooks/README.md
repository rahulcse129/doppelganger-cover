# GPU workstream — Phases 1–7

Current work uses **phase7_colab.ipynb**. It contains fifty held-out images and
explicit diagnostic metadata, with no truth-value files. Run seven cells with
the frozen calibration T4/Python environment and existing HF_TOKEN secret;
allow about three hours plus loading for the six-method reference collection.
Return `phase7-heldout-evidence.zip`, including partial evidence on interruption.
No final metric/target claim exists yet. See `docs/PHASE7.md`.

Current work uses **phase6_colab.ipynb**: thirty calibration pages and one distinct
practice page, no truth values or held-out pages. Run seven cells individually
with T4 and HF_TOKEN Secrets; allow roughly an hour plus loading. Return
`phase6-calibration-evidence.zip`. The uploaded run has now passed review and its
diagnostic freeze selects one follow-up/50s and threshold 0.25. See
`docs/PHASE6_CALIBRATION_REVIEW.md`; new runs need their own checks.

For the current COVER development pilot, use **phase5_colab.ipynb**. It embeds
five fixed development sources, verified prior baseline outputs and explicitly
metadata-assisted evidence. Select T4, reuse HF_TOKEN Secrets, run its eight
numbered cells individually, and return `phase5-development-evidence.zip`.
There are at most eight follow-ups and one initial warm-up, with original reads
reused. The uploaded run now passes independent G5 review: eight follow-ups,
66 passing relations and zero-call replay. See `docs/PHASE5_PILOT_REVIEW.md`.

For the current development baseline, use **phase3_colab.ipynb**, not the setup
proof below. It embeds only the twenty development pages and preserves the
verified model/adapter. Run its six cells and return the development evidence
ZIP. The uploaded Phase 3 run has passed review: see
`docs/PHASE3_BASELINE_REVIEW.md` for the development result and its two errors.

`phase1_colab.ipynb` is a self-contained, unexecuted Colab notebook. Upload it
through Colab's File menu and choose a Python 3.12 or 3.13 NVIDIA GPU runtime. The
notebook contains an embedded, explicitly whitelisted project source archive;
no repository publication or additional source upload is needed.

Set `HF_TOKEN` in Colab Secrets after accepting gated model access. Follow the
numbered cells for pinned custom-source review, three synthetic image reads,
ten warmed profile calls, manual inspection, session restart and cache replay.
The source/API review cell intentionally stops until completed. The supplied
source archive has now been statically reviewed and the adapter corrected; see
`docs/PATRAM_SOURCE_REVIEW.md`. Its live installer checks the downloaded snapshot
against the uploaded Python hashes before the operator acknowledges review.

Read `docs/PHASE1.md` before running. The local notebook remains output-free;
the user's separate actual Colab evidence has now passed the Phase 1 gate.
See `docs/PHASE1_EVIDENCE_REVIEW.md` for the T4 partial-4-bit run, three correct
smoke outputs, measured profile and successful restart replay. This establishes
that specific configuration on those pages, not general quantization accuracy.

Rebuild after source edits with `python -m scripts.build_colab`. The build embeds
only runtime source, configuration, prompt and dependency files; never tokens,
weights, generated images or predictions. Dependencies are locked for Linux
x86_64 / Python 3.12 and 3.13, with matching package pins. Paid hardware requires
separate authorization.
