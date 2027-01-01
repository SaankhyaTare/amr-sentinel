"""Safe inference shell separating genomic evidence, prediction, and lab phenotype."""

from __future__ import annotations

from typing import Any

from amr_sentinel.predict.features import FEATURE_SCHEMA_VERSION
from amr_sentinel.predict.registry import find_compatible_model

PREDICTION_STATUSES = frozenset(
    {
        "PREDICTION_AVAILABLE",
        "INSUFFICIENT_DATA",
        "UNSUPPORTED_ORGANISM",
        "UNSUPPORTED_ANTIBIOTIC",
        "MODEL_NOT_AVAILABLE",
        "MODEL_NOT_VALIDATED",
        "FEATURE_SCHEMA_MISMATCH",
        "OUT_OF_DISTRIBUTION",
        "INVALID_INPUT",
        "PREDICTION_FAILED",
    }
)


def build_unavailable_prediction(
    *,
    status: str,
    organism: str | None,
    antibiotic: str | None,
    reason: str,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    """Return a structured prediction envelope when no valid model can run."""
    if status not in PREDICTION_STATUSES:
        raise ValueError(f"Unsupported prediction status: {status!r}")
    return {
        "status": status,
        "organism": organism,
        "antibiotic": antibiotic,
        "model_id": None,
        "model_version": None,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "predicted_mic": None,
        "predicted_category": None,
        "probability": None,
        "uncertainty": None,
        "validation": {},
        "reason": reason,
        "limitations": limitations
        or [
            "AMR Sentinel is a research prototype, not a clinically validated diagnostic system."
        ],
    }


def predict_susceptibility(
    features: dict[str, Any],
    *,
    antibiotic: str,
    registry_entries: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Attempt compatibility-checked susceptibility prediction without forcing output.

    Currently no trained/validated model weights are shipped in this repository,
    so compatible metadata lookups return explicit unavailability statuses rather
    than fabricated predictions.
    """
    if not isinstance(features, dict):
        return build_unavailable_prediction(
            status="INVALID_INPUT",
            organism=None,
            antibiotic=antibiotic,
            reason="features payload must be a dictionary",
        )

    organism = str(features.get("organism") or "").strip() or None
    abx = str(antibiotic or "").strip() or None
    schema_version = str(features.get("feature_schema_version") or "").strip()

    if not organism or not abx:
        return build_unavailable_prediction(
            status="INSUFFICIENT_DATA",
            organism=organism,
            antibiotic=abx,
            reason="both organism and antibiotic are required for prediction",
        )

    entries = registry_entries if registry_entries is not None else []
    model_meta, lookup_status = find_compatible_model(
        entries,
        organism=organism,
        antibiotic=abx,
        feature_schema_version=schema_version or FEATURE_SCHEMA_VERSION,
    )

    if model_meta is None:
        return build_unavailable_prediction(
            status=lookup_status,
            organism=organism,
            antibiotic=abx,
            reason=f"No compatible validated model found ({lookup_status}).",
        )

    return build_unavailable_prediction(
        status="MODEL_NOT_VALIDATED",
        organism=organism,
        antibiotic=abx,
        reason=(
            f"Metadata found for {model_meta['model_id']}, "
            "but model execution/validation is not yet enabled."
        ),
    )
