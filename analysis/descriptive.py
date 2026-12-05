"""Descriptive statistics for one explicitly supplied numeric series.

No filesystem, network, model, or infrastructure dependency. JSON null is
missing; never impute. Standard deviation is the sample statistic (n-1).
"""
from __future__ import annotations

import json
import math
import statistics
import sys

MAX_INPUT_BYTES = 8192
MAX_VALUES = 512


def validate_values(values):
    if type(values) is not list or not 1 <= len(values) <= MAX_VALUES:
        raise ValueError("INVALID_SERIES_SIZE")
    numbers = []
    for value in values:
        if value is None:
            continue
        if type(value) not in (int, float):
            raise ValueError("NON_NUMERIC_VALUE")
        try:
            if not math.isfinite(value):
                raise ValueError("NON_FINITE_VALUE")
        except OverflowError:
            raise ValueError("NON_FINITE_VALUE") from None
        numbers.append(value)
    return numbers


def summarize(values):
    numbers = validate_values(values)
    n = len(numbers)
    try:
        measures = {
            "mean": statistics.mean(numbers) if n else None,
            "median": statistics.median(numbers) if n else None,
            "minimum": min(numbers) if n else None,
            "maximum": max(numbers) if n else None,
            "sample_stddev": statistics.stdev(numbers) if n > 1 else None,
        }
        if any(v is not None and not math.isfinite(v) for v in measures.values()):
            raise ValueError("NUMERIC_RANGE_EXCEEDED")
    except (OverflowError, statistics.StatisticsError):
        raise ValueError("NUMERIC_RANGE_EXCEEDED") from None
    return {"total_count": len(values), "valid_count": n,
            "missing_count": len(values)-n, **measures}


def analyze_request(payload):
    if type(payload) is not dict or set(payload) != {"values"}:
        raise ValueError("INVALID_INPUT_FIELDS")
    return {"status": "COMPLETED", "statistics": summarize(payload["values"])}


def main():
    raw = sys.stdin.buffer.read(MAX_INPUT_BYTES+1)
    try:
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError("INPUT_TOO_LARGE")
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            raise ValueError("INVALID_JSON") from None
        result = analyze_request(payload)
        print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    except ValueError as exc:
        print(json.dumps({"status": "INVALID_INPUT", "error": str(exc)},
                         separators=(",", ":")))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
