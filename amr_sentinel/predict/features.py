"""Deterministic genomic feature extraction reusing DETECT reports.

Reuses AMR Sentinel's existing AMRFinderPlus and QC/QUAST report outputs
instead of creating a second independent annotation pipeline.

Biological determinants and assembly QC context metrics are kept in
separate namespaces because assembly quality informs prediction reliability
rather than acting as direct evidence of antimicrobial susceptibility.
"""

from __future__ import annotations

from typing import Any

FEATURE_SCHEMA_VERSION = "1.0"

QC_FEATURE_NAMES = (
    "qc_total_length",
    "qc_contig_count",
    "qc_n50",
    "qc_gc_content",
    "qc_ambiguous_bases",
)


def _safe_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clean_symbol(value: Any) -> str:
    return str(value or "").strip()


def extract_features_from_report(report: dict[str, Any]) -> dict[str, Any]:
    """Extract a deterministic, versioned feature dict from a DETECT JSON report.

    Returns a dictionary containing:
      - `feature_schema_version`: schema version string ("1.0")
      - `organism`: identified organism name (or None)
      - `amr_features`: sorted binary presence flags (`amr_gene::<symbol>`,
        `amr_point::<symbol>`) and evidence counts
      - `qc_features`: assembly quality context metrics (separate from AMR evidence)
      - `metadata`: hit counts and source provenance summary
    """
    if not isinstance(report, dict):
        raise ValueError("DETECT report must be a dictionary")

    organism_info = report.get("organism") or {}
    amr_detection = report.get("amr_detection") or {}
    hits = amr_detection.get("hits") or []
    qc = report.get("quality_control") or {}
    genome_records = report.get("genome_analysis") or []

    total_ambiguous = None
    if isinstance(genome_records, list) and genome_records:
        total_ambiguous = float(
            sum(
                int(rec.get("ambiguous_bases") or 0)
                for rec in genome_records
                if isinstance(rec, dict)
            )
        )

    gene_symbols: set[str] = set()
    point_symbols: set[str] = set()
    partial_count = 0
    internal_stop_count = 0
    exact_or_allele_count = 0

    for hit in hits:
        if not isinstance(hit, dict):
            continue
        symbol = _clean_symbol(hit.get("Element symbol") or hit.get("element_symbol"))
        if not symbol:
            continue

        subtype = _clean_symbol(hit.get("Subtype") or hit.get("subtype")).upper()
        method = _clean_symbol(hit.get("Method") or hit.get("method")).upper()

        if subtype in ("POINT", "POINT_DISRUPT") or method.startswith("POINT"):
            point_symbols.add(symbol)
        else:
            gene_symbols.add(symbol)

        if method.startswith("PARTIAL"):
            partial_count += 1
        elif method == "INTERNAL_STOP":
            internal_stop_count += 1
        elif method in ("EXACTX", "EXACTP", "ALLELEX", "ALLELEP"):
            exact_or_allele_count += 1

    amr_features: dict[str, int] = {}
    for symbol in sorted(gene_symbols):
        amr_features[f"amr_gene::{symbol}"] = 1
    for symbol in sorted(point_symbols):
        amr_features[f"amr_point::{symbol}"] = 1

    qc_features: dict[str, float | None] = {
        "qc_total_length": _safe_float(qc.get("total_length")),
        "qc_contig_count": _safe_float(qc.get("contig_count")),
        "qc_n50": _safe_float(qc.get("n50")),
        "qc_gc_content": _safe_float(qc.get("gc_content")),
        "qc_ambiguous_bases": total_ambiguous,
    }

    return {
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "organism": _clean_symbol(organism_info.get("organism")) or None,
        "amr_features": amr_features,
        "qc_features": qc_features,
        "metadata": {
            "total_amr_hits": len(hits),
            "unique_gene_count": len(gene_symbols),
            "unique_point_count": len(point_symbols),
            "exact_or_allele_hits": exact_or_allele_count,
            "partial_hits": partial_count,
            "internal_stop_hits": internal_stop_count,
            "source_report_version": report.get("report_version"),
            "amrfinder_database_version": (
                (report.get("provenance") or {}).get("amrfinderplus") or {}
            ).get("database_version"),
        },
    }
