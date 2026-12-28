# Phase 6 — Calibration collection and evaluation freeze

**Passed for the metadata-assisted synthetic experiment.** Actual calibration and
practice outputs were independently reviewed. The selected point is one follow-up,
50 seconds and threshold 0.25. A committed-source freeze is issued in
`configs/final.freeze.json`. See [the current review](PHASE6_CALIBRATION_REVIEW.md)
for scores, reproduction and limitations. The instructions below reproduce collection.

## Run the actual calibration

1. Upload [phase6_colab.ipynb](../notebooks/phase6_colab.ipynb) to Colab.
2. Select a Python 3.12/3.13 T4 GPU runtime and enable the existing `HF_TOKEN` secret.
3. Run its **seven numbered cells individually**. Cell 3 is a no-model plan;
   cell 5 performs collection; cell 6 verifies zero-call replay.
4. Return `phase6-calibration-evidence.zip` from cell 7. Export partial evidence
   if a worker fails; preserve all journals, caches and locks for inspection.

The notebook contains thirty calibration images from three families, explicit
metadata-assisted evidence contexts and one separate practice image. It contains
no truth values or held-out images. Labels remain in the local evaluation tree.
The source manifest fixes all image/context hashes before inference.

Allow roughly an hour plus loading: about eighty actual reads are expected after
eligibility skips, with an initial upper bound of 92. This includes thirty new
baselines, up to two follow-ups each, a separate practice read and one warm-up.
Each resumed model load adds a disclosed warm-up. No paid compute is purchased.
The project and Drive run use new `phase6` directories; prior runs are preserved.

The practice image has a source hash outside all frozen splits. Its runtime
context contains **no boxes or asserted answerability**. The actual model read
must route to review/abstain with zero follow-up edits. This demonstrates the
unlocalized runtime fallback, not successful automated localization or acceptance.

## Development estimates and prespecified selection

`configs/phase6.costs.json` derives estimates only from the reviewed development
pilot: eight selected reads, median 43.8539 seconds, maximum 47.0711 seconds.
Five percent above that maximum, rounded up to five-second units, gives a
**50-second estimate**. The sample is small and selection-biased; new layouts and
unselected reads are unmeasured. Utility remains eligibility-based, not a learned
probability of correctness.

`configs/phase6.json` prespecifies budgets 0/1/2 and a fixed threshold grid. Candidate
selection uses calibration labels only: require at least thirty accepted fields
and empirical selective risk at most 2%. Among points reaching 80% coverage, choose
the least measured follow-up cost, then greater coverage, lower threshold and
fewer tests. If coverage cannot reach 80%, report the miss and maximize coverage
under the risk cap with the remaining ties. If no risk-feasible policy exists,
the freeze stays blocked. These are empirical selection rules, not statistical
guarantees or achieved targets.

The collection runs the maximum budget without releasing answers. Lower-budget
replay selects before consulting cached responses; missing selected responses
cannot cause new inference. Threshold candidates use the same original-preserving
decision routine. The uploaded run was scored only after review;
development labels did not choose the threshold.

## Metrics and comparison contract

`src/metrics.py` retains all nine fields per document, including parse failures.
It provides exact-match, coverage, selective risk, silent error, detection recall,
false rejection, absent-field hallucination, valid relation pass rate and invalid
construction rates, with explicit numerators/denominators. Zero denominators
produce null. Unparseable absent-field predictions are reported as unobserved and
make their hallucination rate undefined rather than falsely zero. Native-null
misses are separate from normalization failures. Correct absent nulls are excluded
from answerable-field false rejection. Ineligible edits are separate from invalid
constructed edits. Shared duplicate relations are counted once per read.

Seeded document bootstrap provides descriptive intervals and counts undefined
replicates. Three calibration families do not establish independence or reliable
population guarantees. Reader wall time is distinct from GPU-kernel time.

The prespecified comparison protocol retains vanilla, self-check, fixed-order,
seeded random, exhaustive and COVER. Transform methods share eligible candidates
and policy. Random/fixed/COVER use matched call/seconds caps; self-check/exhaustive
costs are separate. Report risk and cost at common achievable coverage without
extrapolation. These comparisons are not yet Phase 7 results.

## Freeze boundary

After the real ZIP returns, independently verify source/model/runtime identities,
actual baseline and selected records, immutable images/masks, budget journals,
zero-call replay and the separate live practice record. Only then score against
the frozen calibration labels, choose the operating point, verify metrics and
bind a frozen policy/configuration to a source commit and all relevant hashes.
The issued freeze binds source commit `b457273fbd1565a585b92ddb291257aac1580d12`.

Keep held-out predictions unopened until the freeze exists. External public pages
remain unverified and cannot be counted in a synthetic experiment. Any synthetic
freeze must explicitly disclose its metadata-assisted scope and deferred external
sample. Runtime localization and competition quantization eligibility remain
limitations. G6 cannot pass from a CPU plan or invented reader outputs.

Local reproduction:

```powershell
python -m scripts.build_calibration_colab
python -m scripts.calibration_run --mode plan --run-dir results/phase6-plan-check
python -m pytest -q
```

The builder can restore the fixed thirty-one assets from the tracked notebook on
a clean checkout. Historical reader/operator/engine source fingerprints are
unchanged. The uploaded run's review and freeze are now recorded separately.
