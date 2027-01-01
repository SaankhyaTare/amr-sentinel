"""Exact-identifier genome-to-phenotype matching for PREDICT."""

from __future__ import annotations

from typing import Any

MATCH_KEY_PRIORITY = ("genome_accession", "biosample_accession", "isolate_id")


def _clean_id(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def match_ast_to_genomes(
    ast_observations: list[dict[str, Any]],
    genome_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Match AST observations to genome records using exact identifiers only.

    Ambiguous matches (more than one distinct genome record matching the same
    identifier) are explicitly flagged and excluded rather than guessed.
    """
    indices: dict[str, dict[str, list[dict[str, Any]]]] = {
        key: {} for key in MATCH_KEY_PRIORITY
    }
    duplicate_genome_keys: list[dict[str, str]] = []

    for genome in genome_records:
        for key in MATCH_KEY_PRIORITY:
            val = _clean_id(genome.get(key))
            if not val:
                continue
            bucket = indices[key].setdefault(val, [])
            bucket.append(genome)
            if len(bucket) == 2:
                duplicate_genome_keys.append({"key": key, "value": val})

    matched: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []

    for obs in ast_observations:
        found_key = None
        candidates: list[dict[str, Any]] = []

        for key in MATCH_KEY_PRIORITY:
            val = _clean_id(obs.get(key))
            if val and val in indices[key]:
                found_key = key
                candidates = indices[key][val]
                break

        if not candidates:
            unmatched.append(
                {
                    "observation_id": obs.get("observation_id"),
                    "isolate_id": obs.get("isolate_id"),
                    "genome_accession": obs.get("genome_accession"),
                    "reason": "no_exact_identifier_match",
                }
            )
            continue

        if len(candidates) > 1:
            ambiguous.append(
                {
                    "observation_id": obs.get("observation_id"),
                    "matched_on": found_key,
                    "candidate_count": len(candidates),
                    "reason": "ambiguous_multiple_genome_matches",
                }
            )
            continue

        matched.append(
            {
                **obs,
                "matched_on": found_key,
                "matched_genome_accession": candidates[0].get("genome_accession"),
            }
        )

    return {
        "matched": matched,
        "unmatched": unmatched,
        "ambiguous": ambiguous,
        "report": {
            "total_ast_observations": len(ast_observations),
            "total_genome_records": len(genome_records),
            "matched_observations": len(matched),
            "unmatched_observations": len(unmatched),
            "ambiguous_matches": len(ambiguous),
            "duplicate_matches": len(duplicate_genome_keys),
            "duplicate_genome_keys": duplicate_genome_keys,
        },
    }
