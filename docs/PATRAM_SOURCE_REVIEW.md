# Uploaded Patram source review

The user supplied `patram-source-review.zip` after downloading the pinned source
in Colab. Inspected the uploaded Python source as text and AST; did not import,
execute or independently fetch gated model code. Per-file hashes and archive
identity are recorded in `PATRAM_SOURCE_REVIEW.json`. The archive contains only
Python files, so JSON/tokenizer/weight content is not covered by this review.
Its claimed Hub revision is checked against the session manifest but was not
independently authenticated against the gated repository.

## API and dtype findings

The official `examples/inference_hf.py` and `examples/hf_examples.py` use
`processor.tokenizer.apply_chat_template`, `processor(text=..., images=...,
return_tensors="pt").to(model.device)`, and processor postprocessing of only the
generated completion tokens. Updated the project adapter to match that recipe.
Integer pooling/grid metadata is transferred without casting. The model casts
pixels to the vision patch projection's own dtype.

In `modeling_patram15.py`, `get_visual_features` explicitly reads
`vision_tower.patch_embedding.weight.dtype` and casts image patches to it.
Quantizing that projection into packed integer weights would therefore also cast
the image input to integers. The experimental 4-bit configuration now excludes
`model.vision_tower`, `model.adapter` and `lm_head`, and verifies the visual patch
weights remain floating point after load. Transformer 4.57.6's
[4-bit quantizer](https://github.com/huggingface/transformers/blob/v4.57.6/src/transformers/quantizers/quantizer_bnb_4bit.py)
honors `llm_int8_skip_modules`; its
[replacement implementation](https://github.com/huggingface/transformers/blob/v4.57.6/src/transformers/integrations/bitsandbytes.py)
also excludes descendants of the configured module paths.

The uploaded model explicitly supports `logits_to_keep`; generation now sets it
to 1 to avoid allocating vocabulary logits for every prompt token during prefill.
No image resolution, crop count, prompt, model weight or expected label changed.

## Source execution scope

Reviewed imports and relevant initialization paths of the root configuration,
model, processor, image/video processing and shared vision helpers, plus static
structure/imports of the other uploaded examples and vLLM helpers. Video-only
code includes URL fetches and optional decoder imports; the image path does not
invoke those operations. The vLLM registration helper modifies installed vLLM
files when run and is not part of this Transformers execution path. The project
does not execute the bundled example task suite or load its document assets.

This is a static engineering review, not a complete security audit or a claim
that every possible execution path is safe. Model loading, T4 memory fit, finite
FP16 computation, CUDA support and real quantized image-to-JSON output still need
the actual GPU run. Keep G1 blocked until genuine evidence exists.

## Apply to the existing session

`notebooks/phase1_adapter_fix.py` embeds only the corrected project adapter and
the reviewed source hashes. It verifies the current snapshot against every
uploaded Python file before changing the adapter, refuses to change a started
inference run, and saves a static review receipt. No weights or remote source are
executed by the installer.

Upload this file using `google.colab.files.upload()`, then call
`phase1_adapter_fix.install(PROJECT, SNAPSHOT, RUN_DIR)`. After success, set the
section-6 acknowledgement to True, run section 6, then proceed to sections 7–8.
There is no need to reinstall dependencies or discard the user's runtime.

## Restart recovery

The original embedded bootstrap overwrote the live adapter patch when section 1
was rerun after restarting. The inference runner correctly rejects the resulting
source mismatch as `RUN_CONFIG_CHANGED`. The bootstrap now preserves existing
modified runtime files rather than silently replacing them.

For a session using the original bootstrap, the updated installer exposes
`restore_for_replay(PROJECT, RUN_DIR)`. It first checks the adapter review receipt
and computes the full proposed source fingerprint across the adapter, phase1
utilities, schema and inference runner. It restores the adapter only if that
fingerprint exactly equals the one stored for the actual run. It changes no
inference record, run configuration, runtime identity or review receipt. It does
not execute a model or bypass replay checks. Other mismatches require inspection
of `last_error.json`; do not delete records or start a replacement run as a repair.
