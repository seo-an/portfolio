"""Typed field rules for mapping schema 1.1 (self-contained).

Like ``runner.py`` this file imports nothing from Common or any calculator, so
the normalizer still runs alone. It carries no company name, company alias, pay
item, or policy: every alias, code meaning and format arrives in the caller's
mapping JSON. A blank source value is never turned into 0 or an empty string.
"""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

KINDS = ("str", "date", "time", "datetime", "decimal", "int", "bool")
FIELD_KEYS = {"source", "type", "format", "value_map", "default", "required"}


class FieldRuleError(ValueError):
    """The mapping declares an unsupported or inconsistent field rule."""


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def convert_value(value: Any, *, kind: str = "str", fmt: str | None = None) -> Any:
    """Convert one primitive to a JSON-compatible canonical value."""
    if kind == "str":
        return str(value).strip()
    if kind == "date":
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        text = str(value).strip()
        return (datetime.strptime(text, fmt).date() if fmt
                else date.fromisoformat(text)).isoformat()
    if kind == "time":
        if isinstance(value, datetime):
            parsed = value.timetz()
        elif isinstance(value, time):
            parsed = value
        else:
            text = str(value).strip()
            parsed = (datetime.strptime(text, fmt).time() if fmt
                      else time.fromisoformat(text))
        if parsed.second or parsed.microsecond or parsed.tzinfo is not None:
            raise ValueError("clock time must have naive minute precision")
        return parsed.isoformat(timespec="minutes")
    if kind == "datetime":
        if isinstance(value, datetime):
            parsed = value
        else:
            text = str(value).strip()
            parsed = (datetime.strptime(text, fmt) if fmt
                      else datetime.fromisoformat(text))
        if parsed.second or parsed.microsecond:
            raise ValueError("datetime must have minute precision")
        return parsed.isoformat(timespec="minutes")
    if kind in ("decimal", "int"):
        if isinstance(value, bool):
            raise ValueError("boolean is not a number")
        number = Decimal(str(value).strip().replace(",", ""))
        if not number.is_finite():
            raise ValueError("non-finite number")
        if kind == "decimal":
            return format(number, "f")
        if number != number.to_integral_value():
            raise ValueError("integer required")
        return int(number)
    if kind == "bool":
        if isinstance(value, bool):
            return value
        lowered = str(value).strip().lower()
        if lowered in ("true", "1", "yes", "y"):
            return True
        if lowered in ("false", "0", "no", "n"):
            return False
        raise ValueError("boolean needs a value_map or true/false")
    raise FieldRuleError(f"unsupported field type: {kind}")


def parse_field(output: str, spec: Any) -> dict[str, Any]:
    """Return ``{"aliases": [...], **options}`` for one output field."""
    options = {"source": spec} if isinstance(spec, str) else spec
    if not isinstance(options, Mapping) or set(options) - FIELD_KEYS:
        raise FieldRuleError(f"field {output!r}: unsupported field definition")
    source = options.get("source")
    aliases = [source] if isinstance(source, str) else source
    if (not isinstance(aliases, list) or not aliases
            or any(not isinstance(a, str) or not a.strip() for a in aliases)
            or len(set(aliases)) != len(aliases)):
        raise FieldRuleError(f"field {output!r}: source must be a name or unique list of names")
    kind = options.get("type", "str")
    if kind not in KINDS:
        raise FieldRuleError(f"field {output!r}: unsupported type")
    if "format" in options and (kind not in ("date", "time", "datetime")
                                or not isinstance(options["format"], str)
                                or not options["format"]):
        raise FieldRuleError(f"field {output!r}: format applies to date/time/datetime text")
    value_map = options.get("value_map")
    if value_map is not None and (
            not isinstance(value_map, dict) or not value_map
            or any(not isinstance(k, str) for k in value_map)):
        raise FieldRuleError(f"field {output!r}: value_map must be a nonempty object")
    if not isinstance(options.get("required", False), bool):
        raise FieldRuleError(f"field {output!r}: required must be true or false")
    return {**options, "aliases": aliases}


def parse_fields(fields: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Validate every field and reject one source column feeding two outputs."""
    parsed = {name: parse_field(name, spec) for name, spec in fields.items()}
    seen: set[str] = set()
    for name, rule in parsed.items():
        for alias in rule["aliases"]:
            if alias in seen:
                raise FieldRuleError(f"source column {alias!r} is mapped more than once")
            seen.add(alias)
    return parsed


def normalize_row(
    row: Mapping[str, Any], rules: Mapping[str, Mapping[str, Any]],
    required: set[str],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return converted values and issues (codes and field names, no cell values)."""
    values: dict[str, Any] = {}
    issues: list[dict[str, Any]] = []
    for name, rule in rules.items():
        populated = [row[a] for a in rule["aliases"] if a in row and not is_blank(row[a])]
        populated = [v.strip() if isinstance(v, str) else v for v in populated]
        if len(populated) > 1 and any(v != populated[0] for v in populated[1:]):
            issues.append({"code": "NORMALIZER_ALIAS_CONFLICT", "fields": [name]})
            continue
        if populated:
            value = populated[0]
        elif "default" in rule:
            value = rule["default"]
        elif name in required or rule.get("required", False):
            issues.append({"code": "NORMALIZER_REQUIRED_VALUE_MISSING", "fields": [name]})
            continue
        else:
            values[name] = None
            continue
        try:
            if rule.get("value_map") is not None:
                key = str(value).strip()
                if key not in rule["value_map"]:
                    raise ValueError("value is not in value_map")
                value = rule["value_map"][key]
            if "type" in rule:
                value = convert_value(value, kind=rule.get("type", "str"),
                                      fmt=rule.get("format"))
            values[name] = value
        except (ValueError, TypeError, InvalidOperation, OverflowError):
            issues.append({"code": "NORMALIZER_VALUE_INVALID", "fields": [name]})
    return values, issues
