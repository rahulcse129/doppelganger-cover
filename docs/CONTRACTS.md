# Phase 0 contracts

The authority is `src/schema.py`; generated validation schemas live in
`docs/schemas/`. Schema ID `invoice.single_line.v1` covers one page, one line
item, and INR. Currency and task limits are experiment metadata, not extra
invoice prediction keys. Phase 3 raw response parsing is implemented separately
in `src/normalization.py`, with explicit actions and field-review errors. The
existing canonical schema and Phase 1 strict parser/cache remain unchanged.

## Invoice normalization

| Field | Normalized representation | Null semantics |
| --- | --- | --- |
| `invoice_number` | Nonempty source identifier string | Unsupported identifier |
| `invoice_date` | ISO date string `YYYY-MM-DD` | Absent, unreadable or ambiguous date |
| `supplier` | Nonempty supplier name string | Unsupported supplier |
| `quantity` | Nonnegative decimal string; fractions allowed | Unsupported quantity |
| `unit_rate` | Nonnegative decimal string in INR | Unsupported unit rate |
| `subtotal` | Nonnegative decimal string in INR | Unsupported subtotal |
| `tax_rate` | Nonnegative decimal string in percentage points | Unsupported stated rate |
| `tax_amount` | Nonnegative decimal string in INR | Unsupported stated tax |
| `total` | Nonnegative decimal string in INR | Unsupported stated total |

All nine keys are mandatory. Additional prediction keys are rejected. JSON
decimal strings, integers and Python Decimal inputs are accepted; binary floats,
booleans, NaN, Infinity and negative values are rejected. There is no implicit
rounding, inferred tax rate or arithmetic correction. Raw INR formatting and
non-ISO source dates require a separate auditable normalizer in Phase 3.

## Decisions and provenance

`raw_value` retains model-extracted text; `normalized_value` retains the original
canonical answer. The computed `released_value` is read-only and equals the
original answer only for `accepted`. It is null for `review` and `abstain`.
Passing a counterfactual test never supplies a replacement original answer.

Accepted fields require a value, assessed finite heuristic risk and supported
evidence. A null original cannot be accepted. A non-null original rejected by
policy is `review`, even if evidence appears absent; this preserves hallucinated
original values for the audit and metrics. `abstain` requires a null prediction.
All decisions require an explicit reason, even when no valid test was available.
Evidence answerability is a runtime assessment, not benchmark ground truth.

Regions use page-1 pixel coordinates `(x0, y0, x1, y1)` with exclusive end
coordinates. Bounds against image dimensions and localization eligibility are
Phase 3/4 checks; the contract validates positive, ordered rectangles. Runtime
records reject generator diagnostic regions. A missing region is explicitly null.

Live/replay provenance records the official model ID, immutable 40-character
revision, precision, prompt identifier, prompt hash and configuration hash.
Replay additionally references the original inference record ID. These fields
make provenance requirements explicit but cannot independently authenticate a
cache; the actual adapter/cache must enforce them in Phase 3.

Every result has document ID, immutable source SHA-256, optional family ID,
split, evidence mode, original raw response, all nine field decisions, test
records, skip reasons, job-level errors and measured wall-clock latency.
No field truth belongs in the runtime contract. Hashes are identifiers for
integrity and cache use; the project does not implement cryptographic analysis.

## Transformation audit

Each candidate records operator, parameters, source/test hashes, validity reason,
region if known, expected/observed relations, inference record and estimated vs
actual cost. `is_null` expects null; equality relations expect a normalized
string. An invalid/ineligible edit cannot contribute scored pass/fail evidence.
Unevaluated relations are explicitly `not_evaluated`; a null observation in a
completed relation is the model's null answer, not an unrecorded call.

The result validates unique test IDs, source hash consistency and field test
references. Full operator dependency validation and call-budget enforcement are
Phase 4/5 responsibilities, not claims made by contract validation.

## API and errors (planned)

The future API will expose `POST /verify`, `GET /jobs/{id}`,
`GET /jobs/{id}/result` and `GET /health`. No HTTP service is implemented yet.
The result endpoint will use `VerificationResult`; transport and job-state
schemas will be added with the actual product implementation.

`INVALID_FILE`, `NO_GPU`, `MODEL_LOAD_FAILED`, `INVALID_JSON`, `NO_ELIGIBLE_TEST`,
`BUDGET_EXHAUSTED` and `TIMEOUT` are the agreed error vocabulary. Fatal job errors
fail closed: a result with job-level errors cannot release accepted fields.
Ordinary ineligible candidates and budget stops belong in `skip_reasons` and
test traces; a calibrated policy may still make decisions after such stops.
No inference response is fabricated when the model is unavailable.

Generated schemas use validation mode. Computed `released_value` appears in
serialized result output; it is never a writable input. For a Python-model
round trip use `model_dump(round_trip=True)` to exclude computed output fields.
