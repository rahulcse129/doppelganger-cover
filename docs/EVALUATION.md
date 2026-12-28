# Evaluation contract — draft, not results

Phase 6 issued a **metadata-assisted synthetic** freeze in `configs/final.yaml`,
with policy/commit/hash constraints in `configs/final.freeze.json`. Verify with
`python -m scripts.freeze_evaluation --verify` before final runs. The original
`configs/eval.yaml` remains the historical draft. See `PHASE6_CALIBRATION_REVIEW.md`.

## Hypotheses and comparisons

At comparable accepted-field coverage and measured GPU cost, COVER is expected
to reduce incorrectly released fields relative to vanilla Patram, self-check
prompting and random eligible tests. Shared tests are expected to cost less than
exhaustive per-field verification. These remain hypotheses until held-out data
demonstrate them.

Compare vanilla, self-check, seeded random, prespecified fixed order, exhaustive
and adaptive COVER using the same original image, schema, model revision and
precision. Transformation methods share an eligible candidate pool and release
policy. Match follow-up call/seconds budgets for random, fixed and COVER; report
exhaustive and self-check costs separately. Original extraction is one additional
call outside the follow-up test cap. A selected image yields one shared read of
all fields. Do not count the same image/prompt/model/config read twice.

Budget ranking is `sum(weight * risk * utility * (1 - coverage)) / (cost + epsilon)`.
Risk is initially a documented heuristic. Weights are 2 for total and stated tax
fields, 1 otherwise. Distinct field/relation coverage starts at zero and becomes
one after a valid executed test. Development estimates timing and utility;
calibration chooses the threshold. Invalid/inapplicable tests earn no coverage.
Stop after an actual cost overrun; disclose it instead of hiding measured time.

## Metric denominators

One invoice contributes nine fields, including absent/ambiguous fields.
Benchmark truth and answerability are evaluation-only. Empty totals below produce
JSON null. Failed model calls and invalid parses remain in document/error counts;
they are never silently removed from the evaluation denominator.

| Metric | Numerator / denominator |
| --- | --- |
| Normalized exact match | Correct original predictions / all evaluated fields |
| Coverage | Accepted non-null predictions / all evaluated fields |
| Selective risk | Incorrect accepted predictions / accepted predictions |
| Silent error rate | Incorrect accepted predictions / all evaluated fields |
| Error detection recall | Flagged incorrect originals / all incorrect originals |
| False rejection rate | Rejected originally correct answerable predictions / all originally correct answerable predictions |
| Absent-field hallucination rate | Non-null original predictions on absent fields / all truly absent fields |
| Valid test pass rate | Passed valid executed relations / all valid executed relations |
| Invalid test rate | Invalid constructed edits / all constructed edits |

A null prediction is correct for an absent field, but is not an accepted answer
and is excluded from the answerable-field false rejection denominator. A null
prediction is incorrect when the label is answerable. Report illegible and
ambiguous cases separately and predeclare their label policy before freezing.
Flagged original errors mean review/abstain original errors; report native null
misses separately so detection is not misrepresented as solely new discoveries.
Report ineligible candidates as a separate skip count, not invalid constructions.

Record raw counts, document counts, field counts, parse errors, calls, median
warmed inference time and total GPU seconds. Report loading/warm-up/session
overhead separately. Add document-level bootstrap intervals and matched
risk/coverage/cost operating points. If vanilla makes zero errors, relative
improvement is undefined; show absolute results.

## Data and freeze controls

MorphBench-India is a proposed locally generated benchmark. The draft targets
20 development, 30 calibration and 50 held-out pages from disjoint template
families. All mutations follow parent splits. Store seed, family, source hash,
labels, answerability, regions, dependencies and transformation parameters in
evaluation metadata, isolated from the runtime input path.

The proposed 20 external pages need a compatible task and documented license.
If unavailable, explain the alternative; do not invent licensed samples. Do not
redistribute third-party pages before checking permissions. Do not tune on public
benchmark test labels.

Before the final run, freeze dataset manifest/hash, model revision, precision,
prompt, software versions, seed, threshold, policy and commit. Compare no-test
selective, per-field scheduling and nonadaptive-priority ablations if feasible.
Offline replay may query only selected genuine cached responses. A live unseen
document remains required independently of cached evaluation.

Targets: 50% relative silent-error reduction, 80% coverage, 80% detection recall,
and 40% GPU-seconds reduction versus exhaustive at comparable risk and coverage.
None is an achieved result. Counts and thresholds may be revised before freeze
based on measured feasibility; record every change. Never drop difficult final
cases or retune after opening held-out results.
