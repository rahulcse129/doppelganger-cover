# Submission form copy

## Title

Doppelgänger + COVER: Budgeted Evidence Verification for Patram Invoices

## Theme

Track3: Zero Silent Error (Hugging Face model)

## Description - paste into the form

Doppelgänger + COVER adds an evidence-verification layer to Patram 1.5 invoice
extraction. A plausible JSON answer is not enough: we test whether answers follow
controlled changes to the source document while preserving the original prediction.

Doppelgänger constructs three guarded tests: ValueSwap replaces localized values;
EvidenceDrop removes direct, repeated and derivable evidence; DistractorShift
changes an independent field while checking target invariance. Unsafe or
unlocalized edits are skipped, and the original image remains immutable.

COVER ranks eligible tests by heuristic risk, shared field coverage and estimated
cost. One selected image read evaluates multiple field relations. The frozen
calibration-derived setting is one follow-up, a 50-second estimated admission
budget and a 0.25 release threshold. Decisions are accept, review or abstain;
counterfactual replacement values are never released as corrections.

Actual Patram runs on a Tesla T4 demonstrate the pipeline. On 30 synthetic
calibration invoices, the selected point accepts 228/270 fields (84.44%) with
0/228 observed incorrect accepted values. These are calibration results, not a
guarantee of future risk. Four baseline errors are withheld by known diagnostic
answerability/localization guards, not failed transformations. The separate
five-page development pilot has 66 passing relations over eight follow-up reads.

The current website presents genuine recorded examples, raw outputs and evidence
receipts; it is not a live upload/inference service. Generator regions and
answerability are explicitly metadata-assisted. The frozen 50-invoice held-out
comparison is pending verified results. We make no final zero-error or held-out
performance claim. Source hashes, pinned model configuration, durable checkpoints
and zero-call replay support reproducibility.

## Demo Link

https://doppelganger-cover-patram.talentedball256.chatgpt.site

Use the public HTTPS URL after hosting app/. Do not use localhost or a file URL:
those point to this computer and are not accessible to judges. The hosting ZIP is
results/submission-site.zip; index.html is at the ZIP root.

## Repository URL / Source Code

https://github.com/rahulcse129/doppelganger-cover

The public repository is linked above. You can also upload the provided source
ZIP in the Source Code field.

## Instructions to Run - paste into the form

1. For the presentation demo, open the public Demo Link or extract the source ZIP
   and open app/index.html in a browser. No model token or server is required for
   the recorded evidence page.
2. Explore ValueSwap, EvidenceDrop and DistractorShift. Compare original/test
   images, expected versus observed values, raw Patram output and provenance IDs.
   Samples are actual saved responses, not fresh inference.
3. For real inference, upload notebooks/phase7_colab.ipynb to Google Colab and use
   the same pinned Python 3.13/Tesla T4 environment as calibration. Accept the
   gated Patram model access terms and enable a read-only HF_TOKEN secret.
4. Run the seven numbered cells individually. Frozen files and all inputs are
   verified before generation. The full six-method run takes roughly 3-3.5 hours;
   outputs are checkpointed and replay performs no new calls.
5. The current verified numerical results are synthetic calibration and pilot
   results. Final held-out scores are marked pending. No private input, token or
   model weights are included in the source ZIP.

## Snapshots

Upload results/submission-1440.png and results/submission-390.png. Both are below
the visible 3 MB per-image limit. They show the actual local webpage.

## Video URL

https://doppelganger-cover-patram.talentedball256.chatgpt.site/video.html

Captioned, silent two-minute recording using saved synthetic examples and calibration evidence. Final held-out evaluation remains pending.

Suggested two-minute recording:

- 0:00-0:20: Introduce the problem: plausible invoice extractions can be wrong.
- 0:20-0:55: Show the three recorded operator tabs and one source/test comparison.
- 0:55-1:20: Explain shared inference and the frozen verification budget.
- 1:20-1:45: Show 84.44% calibration coverage and zero observed accepted errors,
  explicitly labelled calibration and metadata-assisted.
- 1:45-2:00: Show the pending final-evaluation panel and explain the limitations.

## Presentation

Upload output/pdf/doppelganger-cover-project-brief.pdf as a two-page PDF project
brief. It describes the approach and verified evidence without invented final scores.
