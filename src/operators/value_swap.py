"""Replace all occurrences with invented values, respecting declared dependencies."""

from decimal import Decimal, ROUND_HALF_UP

from src.operators.base import ExpectedRelation, canonical_values, construct, ineligible, invariants
from src.schema import FieldId


def validate_replacements(context, baseline, replacements):
    baseline = canonical_values(baseline)
    if not replacements or any(FieldId(name) not in context.fields for name in replacements):
        raise ValueError("NO_REPLACEMENTS")
    edited = {FieldId(name) for name in replacements}
    if context.closure(edited) != edited:
        raise ValueError("DEPENDENT_FIELDS_REQUIRE_CONSISTENT_SHARED_REPLACEMENT")
    values = canonical_values({**baseline, **replacements})
    for name in edited:
        if context.fields[name].answerability.value != "supported" or not context.fields[name].regions:
            raise ValueError("REPLACEMENT_FIELD_NOT_SUPPORTED")
        if values[name.value] is None or values[name.value] == baseline[name.value]:
            raise ValueError("REPLACEMENT_MUST_BE_NON_NULL_AND_DIFFER_FROM_BASELINE")
        if name.value in {"quantity", "unit_rate", "subtotal", "tax_rate", "tax_amount", "total"}:
            if baseline[name.value] is not None and Decimal(values[name.value]) == Decimal(baseline[name.value]):
                raise ValueError("REPLACEMENT_EQUALS_BASELINE_NUMERICALLY")
    quantum = Decimal(context.money_quantum)
    if not quantum.is_finite() or quantum <= 0:
        raise ValueError("INVALID_DECLARED_ROUNDING")
    for relation in context.equations:
        if edited.intersection(relation.fields):
            a, b, result = [Decimal(values[name.value]) for name in relation.fields]
            expected = a * b if relation.kind == "product" else a * b / 100 if relation.kind == "percentage" else a + b
            if expected.quantize(quantum, rounding=ROUND_HALF_UP) != result:
                raise ValueError("REPLACEMENT_BREAKS_DECLARED_ARITHMETIC")
    rendered = {name.value: values[name.value] for name in edited}
    for name in edited:
        if name.value in {"unit_rate", "subtotal", "tax_amount", "total"}:
            rendered[name.value] = "INR " + rendered[name.value]
        elif name.value == "tax_rate":
            rendered[name.value] += "%"
    return baseline, values, edited, rendered


def apply(source_path, context, baseline, replacements, output_dir):
    try:
        baseline, values, edited, rendered = validate_replacements(context, baseline, replacements)
    except (ValueError, TypeError, ArithmeticError) as exc:
        return ineligible("value_swap", context, str(exc))
    relations = [ExpectedRelation(name.value, "equals_replacement", values[name.value]) for name in sorted(edited)]
    relations += invariants(context, baseline, edited)
    return construct(source_path, context, output_dir, "value_swap", edited, rendered, relations,
                     {"replacements": {name.value: values[name.value] for name in sorted(edited)},
                      "dependency_consistent": True})
