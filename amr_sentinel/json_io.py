"""Strict JSON decoding for untrusted report inputs."""

import json
import math
from typing import Any

MAX_JSON_DEPTH = 128


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key.")
        result[key] = value
    return result


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite JSON number.")
    return number


def _reject_constant(value: str) -> None:
    raise ValueError("Non-finite JSON number.")


def _check_nesting(text: str) -> None:
    depth = 0
    quoted = escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError("JSON nesting is too deep.")
        elif char in "]}":
            depth -= 1


def loads_strict(text: str) -> Any:
    """Decode JSON without duplicate keys or non-finite numbers.

    Excessive nesting is reported as a value error for consistent callers.
    """
    _check_nesting(text)
    try:
        return json.loads(text, object_pairs_hook=_unique_object,
                          parse_float=_finite_float, parse_constant=_reject_constant)
    except RecursionError as error:
        raise ValueError("JSON nesting is too deep.") from error
