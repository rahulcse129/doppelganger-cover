# Data boundary — Phase 2

MorphBench-India v1 now contains 100 generated synthetic invoice pages: 20
development, 30 calibration and 50 held-out. Ten distinct layout families are
assigned to exactly one split before rendering. It is our custom dataset, not
a previously published public benchmark. No external pages were downloaded.

Keep runtime images separate from truth/boxes/dependency metadata. Disjoint
template families define development/calibration/held-out splits before mutations.
All derivatives inherit the parent's split. Publish reproducible generation
seeds and source hashes are recorded in the frozen manifest for this release.

The frozen source tree is `data/generated/morphbench-india-v1/`. Full and
runtime-only archives are in `data/generated/packages/`. See `docs/PHASE2.md`
for the schema, validation evidence, exact dataset hash and commands.

`runtime/<split>/inputs.jsonl` contains only document IDs, image paths and hashes.
`evaluation/<split>/truth.jsonl` contains truth, answerability, source regions,
dependencies and construction metadata. Never pass that evaluation tree to a
reader or evidence localizer in the normal runtime path.

Generated files belong in `data/generated/`; permitted external files in
`data/external/`. Both paths are ignored by default. Only deliberately reviewed
synthetic samples and license-cleared artifacts should later be tracked.
Never include real Aadhaar, PAN, bank or medical records.
