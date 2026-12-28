"""Change an independent field and test the answerable target's invariance."""

from src.operators.base import ExpectedRelation, construct, ineligible, invariants
from src.operators.value_swap import validate_replacements
from src.schema import FieldId


def apply(source_path, context, baseline, target_field, replacements, output_dir):
    try:
        target = FieldId(target_field)
        baseline, values, edited, rendered = validate_replacements(context, baseline, replacements)
    except (ValueError, TypeError, ArithmeticError) as exc:
        return ineligible("distractor_shift", context, str(exc))
    if target in context.closure(edited) or context.closure({target}).intersection(edited):
        return ineligible("distractor_shift", context, "DISTRACTOR_SHARES_TARGET_DEPENDENCY")
    item = context.fields[target]
    if (item.answerability.value != "supported" or not item.validated or not item.complete
            or not item.regions or not item.validation_note.strip() or baseline[target.value] is None):
        return ineligible("distractor_shift", context, "TARGET_NOT_ANSWERABLE_OR_VALIDATED")
    relations = invariants(context, baseline, edited)
    if not any(relation.field_id == target.value for relation in relations):
        return ineligible("distractor_shift", context, "TARGET_HAS_NO_VALID_INVARIANT")
    relations += [ExpectedRelation(name.value, "equals_replacement", values[name.value]) for name in sorted(edited)]
    return construct(source_path, context, output_dir, "distractor_shift", edited, rendered, relations,
                     {"target_field": target.value, "changed_unrelated_fields": sorted(name.value for name in edited),
                      "replacements": {name.value: values[name.value] for name in sorted(edited)}})
