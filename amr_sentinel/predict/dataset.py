"""Normalization adapters and dataset builder for AMR Sentinel PREDICT."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from amr_sentinel.predict.matching import match_ast_to_genomes
from amr_sentinel.predict.schemas import (
    SCHEMA_VERSION,
    normalize_phenotype,
    parse_censored_mic,
)
from amr_sentinel.predict.validation import validate_observations

_LEADING_OP_PATTERN = re.compile(r"^\s*(<=|>=|==|<|>|=)\s*")
_COMBINATION_MIC_PATTERN = re.compile(
    r"^\s*(<=|>=|==|<|>|=)?\s*([0-9]+(?:\.[0-9]+)?)\s*/\s*([0-9]+(?:\.[0-9]+)?)\s*$"
)


def _merge_sign_and_measurement(raw_sign: str, raw_measurement: str) -> str:
    """Combine BV-BRC measurement_sign and measurement without duplicating operators.

    Real BV-BRC rows sometimes contain both measurement_sign='<=' and
    measurement='<=1', or measurement_sign='=' and measurement='==8'.
    """
    cleaned_meas = raw_measurement.strip()
    existing_match = _LEADING_OP_PATTERN.match(cleaned_meas)
    if existing_match:
        return cleaned_meas
    return f"{raw_sign.strip()}{cleaned_meas}"


def normalize_bvbrc_amr_record(
    raw_record: dict[str, Any],
    *,
    observation_id: str,
) -> dict[str, Any] | None:
    """Normalize a raw BV-BRC `genome_amr` JSON record.

    Returns None if the record is NOT backed by laboratory evidence
    (i.e., `evidence != "Laboratory Method"`).
    Handles real-world BV-BRC quirks cleanly:
      - Deduplicates repeated leading signs (`<=` + `<=1`).
      - Separates disk diffusion (`mm`) from MIC measurements.
      - Preserves combination-drug ratios (e.g., `>2/38`) in `mic_ratio_raw`
        without coercing them to a single float.
    """
    evidence = str(raw_record.get("evidence") or "").strip()
    if evidence != "Laboratory Method":
        return None

    raw_measurement = raw_record.get("measurement")
    raw_sign = str(raw_record.get("measurement_sign") or "").strip()
    raw_unit = str(raw_record.get("measurement_unit") or "").strip() or None

    mic_operator: str | None = None
    mic_value: float | None = None
    mic_unit: str | None = None
    mic_ratio_raw: str | None = None
    disk_diffusion_mm: float | None = None

    if raw_measurement is not None and str(raw_measurement).strip() != "":
        combined = _merge_sign_and_measurement(raw_sign, str(raw_measurement))

        if raw_unit and raw_unit.lower() == "mm":
            _, disk_diffusion_mm = parse_censored_mic(combined)
        elif _COMBINATION_MIC_PATTERN.match(combined):
            combo_op, _, _ = _COMBINATION_MIC_PATTERN.match(combined).groups()  # type: ignore[union-attr]
            mic_operator = "=" if combo_op in (None, "==", "=") else combo_op
            mic_ratio_raw = combined
            mic_unit = raw_unit
        else:
            mic_operator, mic_value = parse_censored_mic(combined)
            mic_unit = raw_unit

    genome_id = str(raw_record.get("genome_id") or "").strip()
    return {
        "observation_id": observation_id,
        "isolate_id": genome_id,
        "genome_accession": genome_id,
        "biosample_accession": raw_record.get("biosample_accession"),
        "organism": str(raw_record.get("genome_name") or "").strip(),
        "antibiotic": str(raw_record.get("antibiotic") or "").strip().lower(),
        "mic_value": mic_value,
        "mic_operator": mic_operator,
        "mic_unit": mic_unit,
        "mic_ratio_raw": mic_ratio_raw,
        "disk_diffusion_mm": disk_diffusion_mm,
        "ast_method": str(raw_record.get("laboratory_typing_method") or "").strip(),
        "phenotype": normalize_phenotype(raw_record.get("resistant_phenotype")),
        "interpretation_standard": str(raw_record.get("testing_standard") or "").strip() or None,
        "standard_version": None,
        "study_id": None,
        "replicate_group": None,
        "collection_date": None,
        "source": "BV-BRC genome_amr (Laboratory Method)",
    }


def build_normalized_dataset(
    observations: list[dict[str, Any]],
    genome_records: list[dict[str, Any]],
    *,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate observations, match them to genomes, and optionally persist outputs."""
    valid_observations, exclusion_log = validate_observations(observations)
    match_result = match_ast_to_genomes(valid_observations, genome_records)

    bundle = {
        "schema_version": SCHEMA_VERSION,
        "observations": match_result["matched"],
        "exclusion_log": exclusion_log,
        "matching_report": {
            **match_result["report"],
            "excluded_records": len(exclusion_log),
            "unmatched_details": match_result["unmatched"],
            "ambiguous_details": match_result["ambiguous"],
        },
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "normalized_observations.json").write_text(
            json.dumps(bundle["observations"], indent=2) + "\n",
            encoding="utf-8",
        )
        (output_dir / "exclusion_log.json").write_text(
            json.dumps(bundle["exclusion_log"], indent=2) + "\n",
            encoding="utf-8",
        )
        (output_dir / "matching_report.json").write_text(
            json.dumps(bundle["matching_report"], indent=2) + "\n",
            encoding="utf-8",
        )

    return bundle
