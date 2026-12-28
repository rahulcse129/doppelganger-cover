"""Remove complete direct evidence and its conservative derivation component."""

from src.operators.base import ExpectedRelation, canonical_values, construct, ineligible, invariants
from src.schema import FieldId


def apply(source_path, context, baseline, target_field, output_dir):
    try:
        target = FieldId(target_field)
        baseline = canonical_values(baseline)
    except (ValueError, TypeError) as exc:
        return ineligible("evidence_drop", context, str(exc))
    if context.fields[target].answerability.value != "supported" or not context.fields[target].regions:
        return ineligible("evidence_drop", context, "TARGET_ALREADY_UNSUPPORTED_OR_UNLOCALIZED")
    removed = context.closure({target})
    relations = [ExpectedRelation(name.value, "is_null", None) for name in sorted(removed)]
    relations += invariants(context, baseline, removed)
    return construct(source_path, context, output_dir, "evidence_drop", removed, {}, relations,
                     {"target_field": target.value, "removed_component": sorted(name.value for name in removed),
                      "all_occurrences_and_derivable_evidence": True})
