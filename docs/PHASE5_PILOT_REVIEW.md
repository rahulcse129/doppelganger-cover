# Phase 5 pilot evidence review — G5 passed

The uploaded five-page **metadata-assisted development pilot** passes independent
source, construction, inference, budget and replay review. This establishes the
implemented COVER control flow on those pages. It does not establish runtime
localization, calibrated release or a reliability improvement.

Imported `phase5-development-evidence.zip` unchanged as data under
`results/phase5-colab-import/dfb8ac4944320973/`. Archive SHA256:
`dfb8ac494432097384bf2a96515501a2884042d4487e62d8fd5bbd38c43da7da`.
The archive contains 102 entries (984,063 compressed bytes; 1,399,569 uncompressed).
No uploaded Python/model code was executed. The trusted local reviewer used zero
new model calls. Raw artifacts remain ignored experiment outputs; the tracked
[review receipt](PHASE5_PILOT_REVIEW.json) contains recomputed measurements.

## Observed results

| Item | Independently verified observation |
| --- | --- |
| Sources | Five fixed development pages across both development families; five exact actual Phase 3 baseline records reused |
| Model | Pinned Patram 1.5 revision `02bef1fe7f87ee19288aacca852a7314567e3d96`; Tesla T4; partial NF4 4-bit; recorded compute dtype `torch.bfloat16` |
| Software | Python 3.13.18, Torch 2.10.0, Transformers 4.57.6, Pillow 12.0.0 |
| Candidate pool | Eleven valid constructions, four skips; all decoded test/mask pixels match independently rebuilt constructions |
| Actual reads | Eight unique follow-up reads and one separate warm-up; no new original-image baseline reads |
| Operators selected | Two ValueSwap, four EvidenceDrop, two DistractorShift reads |
| Relations | 66 passed, zero failed, zero not evaluated; 24 native-null removal checks and 42 other relations |
| Admission budget | At most two follow-ups and 100 estimated seconds per document, with 50-second provisional estimates; no actual overruns |
| Follow-up latency | Median 43.8539 seconds; range 41.2908–47.0711 seconds; total 350.2329 seconds |
| Other cost | Warm-up 43.1472 seconds; recorded load/download 210.0443 seconds, both outside the follow-up cap |
| Peak memory | 9.8218 GiB allocated; 11.2461 GiB reserved |
| Replay | Eight cache hits; zero new follow-ups/warm-ups and no model load; identical decisions, relations, rankings and historical costs |
| Field decisions | 43 review, two abstain, zero accepted; no calibrated policy supplied |
| Errors | No parse failures, timeouts or token-limit truncations in the actual warm-up/follow-ups |

Reader-call latency is not a measurement of GPU kernel time alone. The recorded
BF16 compute dtype does not prove native T4 BF16 execution. These artifact checks
establish internal consistency and provenance matching of the uploaded run; they
cannot independently authenticate remote hardware execution.

| Development profile | Selected reads | Actual follow-up seconds | Stop reason |
| --- | ---: | ---: | --- |
| Complete | 2 | 88.8075 | Max tests reached |
| Repeated total | 2 | 86.4700 | Max tests reached |
| Absent supplier | 2 | 87.2477 | Candidates exhausted |
| Ambiguous date | 2 | 87.7078 | Max tests reached |
| Mild scan | 0 | 0 | No eligible test |

The repeated-total drop erases the duplicate amount-due occurrence as well as
the six connected numeric fields. The scan correctly consumes no follow-up
budget. The absent supplier edit is skipped. No unselected inference responses
are consulted during replay.

## Independent checks and cross-platform correction

Matched all exported project/config/prompt files against trusted source bytes,
the model source inventory against its prior review receipt, runtime identity
and load sessions, and all bundled image/baseline/evidence hashes against the
fixed pilot manifest. Rebuilt candidate identities, masks and relation expectations
from trusted code and fixed diagnostic inputs. Checked actual inference-envelope
hashes, cache keys, raw-to-normalized parses, selected-image references, sequential
timings, peak memory bounds, and both live/replay aggregate counts and costs.

The original reviewer required Windows and Colab PNG files to have identical
compressed bytes. All eleven test-copy/mask pairs instead have **identical decoded
pixels** but different PNG compression bytes. Corrected only the local reviewer:
require identical pixel arrays, dimensions, modes and metadata, then verify the
actual archived file hashes against the construction audits and use those actual
hashes for scheduler/cache replay. Sources, archived files and fingerprinted
engine/reader code are unchanged. Changed pixels, masks, hash claims or relation
expectations still fail; five new negative/encoding tests cover this boundary.
The full CPU regression suite passes: **232 tests in 47.54 seconds**.

Representative visual checks include the original ambiguous-date page, the
repeated-total ValueSwap, and the repeated-total EvidenceDrop. No human inspection
receipt is inferred from successful JSON.

## Preserved limitation: passing tests do not prove correct originals

For document `mbi-83c1003e4fa5ddbae9987f28`, the source date is `03/04/2026` with
no declared day/month convention. The original baseline and both selected
follow-ups output `2026-04-03`. This remains the unsupported interpretation
recorded in [the Phase 3 failures](PHASE3_FAILURE_CASES.json). The diagnostic
context marks the date ambiguous, so it earns no invariant-relation pass; its
original value remains **review** and its released value is null.

The two abstentions preserve the original repeated-total page's null date and the
absent-supplier page's null supplier. All other non-null originals also remain
review because no frozen calibration receipt exists. No corrected values or
calibrated coverage/risk numbers are claimed. The 66 passing checks are relations,
not 66 independently verified original answers.

## Reproduce and stop boundary

With the imported evidence and fixed assets present:

```powershell
python -m scripts.review_cover_pilot --evidence-root results/phase5-colab-import/dfb8ac4944320973
python -m pytest -q
```

G5 passes for this metadata-assisted development pilot. Phase 6 is next:
development cost estimates, actual calibration runs, threshold/default-budget
selection, metric verification and freeze. Runtime localization, the separate
unseen live example, external data permissions and held-out gains remain pending.
Final evaluation settings were not changed and no later phase was started.
