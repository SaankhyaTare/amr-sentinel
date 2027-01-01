"""Standardized observation schema and censored-MIC parsing for PREDICT."""

from __future__ import annotations

import math
import re
from typing import Any

SCHEMA_VERSION = "1.0"

ALLOWED_MIC_OPERATORS = frozenset({"=", "==", "<", "<=", ">", ">="})
ALLOWED_PHENOTYPES = frozenset({"S", "I", "R", "SDD"})

PHENOTYPE_ALIASES = {
    "s": "S",
    "susceptible": "S",
    "sensitive": "S",
    "i": "I",
    "intermediate": "I",
    "susceptible, increased exposure": "I",
    "r": "R",
    "resistant": "R",
    "sdd": "SDD",
    "susceptible-dose dependent": "SDD",
}

REQUIRED_OBSERVATION_FIELDS = (
    "observation_id",
    "isolate_id",
    "genome_accession",
    "organism",
    "antibiotic",
    "ast_method",
    "source",
)

_CENSORED_MIC_PATTERN = re.compile(
    r"^\s*(<=|>=|==|<|>|=)?\s*([0-9]+(?:\.[0-9]+)?)\s*$"
)


def normalize_phenotype(raw_value: Any) -> str | None:
    """Normalize a raw laboratory AST category to S/I/R/SDD or None."""
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if not text:
        return None
    return PHENOTYPE_ALIASES.get(text.lower(), text.upper())


def parse_censored_mic(raw_value: Any) -> tuple[str | None, float | None]:
    """Parse a MIC string or number while preserving censoring operators.

    Examples:
        "<=0.5" -> ("<=", 0.5)
        ">64"   -> (">", 64.0)
        "==2"   -> ("=", 2.0)
        4       -> ("=", 4.0)
        None    -> (None, None)

    Raises:
        ValueError: If the value is non-numeric, non-finite, or <= 0.
    """
    if raw_value is None:
        return None, None

    if isinstance(raw_value, bool):
        raise ValueError(f"Boolean value is not a valid MIC: {raw_value!r}")

    if isinstance(raw_value, (int, float)):
        numeric = float(raw_value)
        if not math.isfinite(numeric) or numeric <= 0:
            raise ValueError(f"MIC value must be finite and > 0, got {raw_value!r}")
        return "=", numeric

    text = str(raw_value).strip()
    if not text:
        return None, None

    match = _CENSORED_MIC_PATTERN.match(text)
    if not match:
        raise ValueError(f"Unable to parse MIC value: {raw_value!r}")

    raw_op, raw_num = match.groups()
    numeric = float(raw_num)
    if not math.isfinite(numeric) or numeric <= 0:
        raise ValueError(f"MIC value must be finite and > 0, got {raw_value!r}")

    operator = "=" if raw_op in (None, "==", "=") else raw_op
    return operator, numeric
