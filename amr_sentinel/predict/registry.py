"""Versioned model registry metadata and strict compatibility checks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MODEL_REGISTRY_VERSION = "1.0"

REQUIRED_MODEL_METADATA_FIELDS = (
    "model_id",
    "organism",
    "antibiotic",
    "target",
    "model_version",
    "feature_schema_version",
    "dataset_version",
    "training_date",
    "validation_strategy",
    "calibrated",
    "clinical_validation",
)


def validate_model_metadata(metadata: dict[str, Any]) -> list[str]:
    """Validate required fields on a model registry metadata dictionary."""
    errors: list[str] = []
    if not isinstance(metadata, dict):
        return ["model metadata must be a dictionary"]

    for field in REQUIRED_MODEL_METADATA_FIELDS:
        if field not in metadata:
            errors.append(f"missing_field:{field}")

    for str_field in (
        "model_id",
        "organism",
        "antibiotic",
        "target",
        "model_version",
        "feature_schema_version",
        "dataset_version",
        "training_date",
        "validation_strategy",
    ):
        val = metadata.get(str_field)
        if str_field in metadata and (not isinstance(val, str) or not val.strip()):
            errors.append(f"invalid_string:{str_field}")

    for bool_field in ("calibrated", "clinical_validation"):
        if bool_field in metadata and not isinstance(metadata.get(bool_field), bool):
            errors.append(f"invalid_boolean:{bool_field}")

    return errors


def load_registry_index(registry_dir: Path) -> list[dict[str, Any]]:
    """Load validated model metadata entries from JSON files in registry_dir."""
    if not registry_dir.is_dir():
        return []
    entries: list[dict[str, Any]] = []
    for path in sorted(registry_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and not validate_model_metadata(payload):
            entries.append(payload)
    return entries


def find_compatible_model(
    entries: list[dict[str, Any]],
    *,
    organism: str,
    antibiotic: str,
    feature_schema_version: str,
) -> tuple[dict[str, Any] | None, str]:
    """Locate a compatible model without silently substituting another target.

    Returns:
        (model_metadata_or_none, status_code)
    """
    org_norm = organism.strip().lower()
    abx_norm = antibiotic.strip().lower()

    if not entries:
        return None, "MODEL_NOT_AVAILABLE"

    org_matches = [
        m for m in entries if str(m.get("organism", "")).strip().lower() == org_norm
    ]
    if not org_matches:
        return None, "UNSUPPORTED_ORGANISM"

    abx_matches = [
        m for m in org_matches if str(m.get("antibiotic", "")).strip().lower() == abx_norm
    ]
    if not abx_matches:
        return None, "UNSUPPORTED_ANTIBIOTIC"

    schema_matches = [
        m
        for m in abx_matches
        if str(m.get("feature_schema_version", "")).strip() == feature_schema_version.strip()
    ]
    if not schema_matches:
        return None, "FEATURE_SCHEMA_MISMATCH"

    # Prefer the most recent training_date deterministically.
    selected = sorted(
        schema_matches,
        key=lambda m: (str(m.get("training_date", "")), str(m.get("model_version", ""))),
        reverse=True,
    )[0]
    return selected, "MODEL_FOUND"
