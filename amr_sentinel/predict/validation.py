"""Validation and exclusion logging for normalized AST observations."""

from __future__ import annotations

import math
from typing import Any

from amr_sentinel.predict.schemas import (
    ALLOWED_MIC_OPERATORS,
    ALLOWED_PHENOTYPES,
    REQUIRED_OBSERVATION_FIELDS,
)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_observation(record: dict[str, Any]) -> list[str]:
    """Validate a single normalized AST observation.

    Returns a list of human-readable error strings (empty if valid).
    """
    errors: list[str] = []

    if not isinstance(record, dict):
        return ["observation must be a dictionary"]

    for field in REQUIRED_OBSERVATION_FIELDS:
        if not _is_nonempty_str(record.get(field)):
            errors.append(f"missing_or_empty:{field}")

    mic_value = record.get("mic_value")
    mic_operator = record.get("mic_operator")
    mic_unit = record.get("mic_unit")
    phenotype = record.get("phenotype")

    if mic_value is None and phenotype is None:
        errors.append("missing_outcome:both_mic_and_phenotype_are_null")

    if mic_value is not None:
        if isinstance(mic_value, bool) or not isinstance(mic_value, (int, float)):
            errors.append(f"invalid_mic_value:{mic_value!r}")
        elif not math.isfinite(float(mic_value)) or float(mic_value) <= 0:
            errors.append(f"invalid_mic_value:{mic_value!r}")

        if mic_operator not in ALLOWED_MIC_OPERATORS:
            errors.append(f"invalid_mic_operator:{mic_operator!r}")

        if not _is_nonempty_str(mic_unit):
            errors.append("missing_or_empty:mic_unit")
    elif mic_operator is not None:
        errors.append("unexpected_mic_operator_without_mic_value")

    if phenotype is not None and phenotype not in ALLOWED_PHENOTYPES:
        errors.append(f"unsupported_phenotype:{phenotype!r}")

    return errors


def validate_observations(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate observations, remove duplicates, and flag conflicts.

    Returns:
        (valid_records, exclusion_log)
    """
    valid: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []

    seen_exact: set[tuple[str, str, str, str]] = set()
    by_isolate_drug: dict[tuple[str, str], list[dict[str, Any]]] = {}

    # Pass 1: per-record schema validation and exact deduplication.
    candidates: list[dict[str, Any]] = []
    for index, record in enumerate(records):
        errors = validate_observation(record)
        if errors:
            exclusions.append(
                {
                    "index": index,
                    "observation_id": record.get("observation_id") if isinstance(record, dict) else None,
                    "reasons": errors,
                }
            )
            continue

        exact_key = (
            record["isolate_id"].strip(),
            record["genome_accession"].strip(),
            record["antibiotic"].strip().lower(),
            record["ast_method"].strip().lower(),
        )
        if exact_key in seen_exact:
            exclusions.append(
                {
                    "index": index,
                    "observation_id": record["observation_id"],
                    "reasons": ["duplicate_observation"],
                }
            )
            continue

        seen_exact.add(exact_key)
        candidates.append(record)
        pair_key = (record["isolate_id"].strip(), record["antibiotic"].strip().lower())
        by_isolate_drug.setdefault(pair_key, []).append(record)

    # Pass 2: detect conflicting AST phenotypes or MICs for the same isolate+antibiotic.
    conflicting_pairs: set[tuple[str, str]] = set()
    for pair_key, group in by_isolate_drug.items():
        if len(group) < 2:
            continue
        phenotypes = {r.get("phenotype") for r in group if r.get("phenotype") is not None}
        mics = {
            (r.get("mic_operator"), r.get("mic_value"), r.get("mic_unit"))
            for r in group
            if r.get("mic_value") is not None
        }
        if len(phenotypes) > 1 or len(mics) > 1:
            conflicting_pairs.add(pair_key)

    for record in candidates:
        pair_key = (record["isolate_id"].strip(), record["antibiotic"].strip().lower())
        if pair_key in conflicting_pairs:
            exclusions.append(
                {
                    "observation_id": record["observation_id"],
                    "isolate_id": record["isolate_id"],
                    "antibiotic": record["antibiotic"],
                    "reasons": ["conflicting_ast_measurement"],
                }
            )
            continue
        valid.append(record)

    return valid, exclusions
