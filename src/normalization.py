"""Auditable normalization of model JSON; never reads source labels or repairs missing keys."""

from datetime import date
from decimal import Decimal, InvalidOperation
import json
import re

from src.schema import FieldId, Invoice

FIELDS = tuple(field.value for field in FieldId)
NUMERIC = {"quantity", "unit_rate", "subtotal", "tax_rate", "tax_amount", "total"}
MONEY = {"unit_rate", "subtotal", "tax_amount", "total"}
MONTHS = {name: i + 1 for i, name in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
NUMBER = re.compile(r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?")


def normalize_date(value):
    if not isinstance(value, str):
        raise ValueError("INVALID_DATE_TYPE")
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value).isoformat()
    match = re.fullmatch(r"(\d{1,2})[ /.-](\d{1,2})[ /.-](\d{4})", value)
    if match:
        first, second, year = map(int, match.groups())
        if first <= 12 and second <= 12 and first != second:
            raise ValueError("AMBIGUOUS_DATE")
        if first > 12 or first == second:
            return date(year, second, first).isoformat()
        if second > 12:
            return date(year, first, second).isoformat()
    match = re.fullmatch(r"(\d{1,2})[ -]([A-Za-z]{3,9})[ ,-]+(\d{4})", value)
    if match and match[2][:3].lower() in MONTHS:
        return date(int(match[3]), MONTHS[match[2][:3].lower()], int(match[1])).isoformat()
    raise ValueError("INVALID_DATE")


def normalize_number(field, value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("INVALID_NUMBER_TYPE")
    if isinstance(value, str):
        cleaned = value.strip()
        if field in MONEY:
            cleaned = re.sub(r"^(?:INR\s*|Rs\.?\s*|₹\s*)", "", cleaned, flags=re.IGNORECASE)
        if field == "tax_rate" and cleaned.endswith("%"):
            cleaned = cleaned[:-1].strip()
        if not NUMBER.fullmatch(cleaned):
            raise ValueError("INVALID_NUMBER_FORMAT")
        number = Decimal(cleaned.replace(",", ""))
    else:
        number = Decimal(value)
    if not number.is_finite() or number < 0:
        raise ValueError("INVALID_NUMBER_RANGE")
    return format(number, "f")


def parse_output(raw):
    result = {"normalized": None, "native_null_fields": [], "field_errors": {},
              "actions": {}, "error": None}

    def object_pairs(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out

    try:
        parsed = json.loads(raw, parse_float=Decimal, object_pairs_hook=object_pairs,
                            parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
        if not isinstance(parsed, dict) or set(parsed) != set(FIELDS):
            raise ValueError("exact invoice keys required")
    except (ValueError, TypeError):
        result["error"] = "INVALID_JSON"
        return result
    normalized = {}
    for field in FIELDS:
        value = parsed[field]
        if value is None:
            normalized[field] = None
            result["native_null_fields"].append(field)
            continue
        try:
            if field in NUMERIC:
                converted = normalize_number(field, value)
            elif field == "invoice_date":
                converted = normalize_date(value)
            elif isinstance(value, str) and value.strip():
                converted = value.strip()
            else:
                raise ValueError("INVALID_TEXT_TYPE")
            normalized[field] = converted
            if not isinstance(value, str) or converted != value:
                result["actions"][field] = {"original": str(value), "normalized": converted}
        except (ValueError, InvalidOperation):
            normalized[field] = None
            code = "AMBIGUOUS_DATE" if field == "invoice_date" and isinstance(value, str) and re.fullmatch(
                r"\s*(\d{1,2})[ /.-](\d{1,2})[ /.-](\d{4})\s*", value) and _ambiguous(value) else "INVALID_VALUE"
            result["field_errors"][field] = {"code": code, "original": str(value)}
    result["normalized"] = Invoice.model_validate(normalized).model_dump(mode="json")
    return result


def _ambiguous(value):
    parts = re.split(r"[ /.-]", value.strip())
    return 1 <= int(parts[0]) <= 12 and 1 <= int(parts[1]) <= 12 and parts[0] != parts[1]
