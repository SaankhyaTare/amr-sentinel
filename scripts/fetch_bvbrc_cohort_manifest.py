"""Build a paired genome-metadata manifest from a validated BV-BRC AMR snapshot.

Reads a downloaded BV-BRC `genome_amr` JSON snapshot, filters to a single
antibiotic with binary laboratory S/R labels (explicitly logging excluded I or
missing-phenotype rows), and fetches matching genome metadata (`assembly_accession`,
`biosample_accession`, `bioproject_accession`, assembly QC fields, and `mlst`)
from the BV-BRC `genome` RQL API.

Uses only Python standard library. No genomes are downloaded here and no
phenotype labels are fabricated.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Allow running directly as `python scripts/fetch_bvbrc_cohort_manifest.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from amr_sentinel.predict import normalize_bvbrc_amr_record, validate_observations  # noqa: E402

BVBRC_GENOME_API_BASE = "https://www.bv-brc.org/api/genome/"
USER_AGENT = "AMR-Sentinel-Cohort-Builder/0.1 (research prototype)"

GENOME_SELECT_FIELDS = (
    "genome_id",
    "genome_name",
    "taxon_id",
    "assembly_accession",
    "biosample_accession",
    "bioproject_accession",
    "genome_length",
    "contigs",
    "contig_n50",
    "gc_content",
    "mlst",
    "isolation_country",
    "collection_year",
)


def build_bvbrc_genome_query_url(genome_ids: list[str]) -> str:
    """Build a BV-BRC RQL URL fetching metadata for exact genome_id values."""
    cleaned = sorted({gid.strip() for gid in genome_ids if gid and gid.strip()})
    if not cleaned:
        raise ValueError("genome_ids must contain at least one non-empty ID")
    id_list = ",".join(cleaned)
    select = ",".join(GENOME_SELECT_FIELDS)
    limit = max(len(cleaned), 1)
    return (
        f"{BVBRC_GENOME_API_BASE}?in(genome_id,({id_list}))"
        f"&select({select})&limit({limit})&http_accept=application/json"
    )


def select_binary_cohort(
    raw_amr_rows: list[dict[str, Any]],
    *,
    antibiotic: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Normalize, validate, and select binary S/R observations for one antibiotic."""
    target_abx = antibiotic.strip().lower()
    normalized = [
        rec
        for idx, row in enumerate(raw_amr_rows, 1)
        if (rec := normalize_bvbrc_amr_record(row, observation_id=f"BVBRC_{idx:04d}"))
        is not None
    ]
    valid, exclusions = validate_observations(normalized)

    selected: list[dict[str, Any]] = []
    cohort_exclusions = list(exclusions)
    for rec in valid:
        if rec["antibiotic"] != target_abx:
            continue
        phenotype = rec.get("phenotype")
        if phenotype not in ("S", "R"):
            cohort_exclusions.append(
                {
                    "observation_id": rec["observation_id"],
                    "isolate_id": rec["isolate_id"],
                    "antibiotic": rec["antibiotic"],
                    "reasons": [f"non_binary_phenotype:{phenotype!r}"],
                }
            )
            continue
        selected.append(rec)

    return selected, cohort_exclusions


def merge_cohort_manifest(
    selected_obs: list[dict[str, Any]],
    genome_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join binary S/R AST observations to BV-BRC genome metadata by exact genome_id."""
    by_id: dict[str, list[dict[str, Any]]] = {}
    for row in genome_rows:
        gid = str(row.get("genome_id") or "").strip()
        if gid:
            by_id.setdefault(gid, []).append(row)

    manifest: list[dict[str, Any]] = []
    for obs in selected_obs:
        gid = obs["isolate_id"]
        matches = by_id.get(gid, [])
        gmeta = matches[0] if len(matches) == 1 else {}
        match_status = (
            "matched"
            if len(matches) == 1
            else ("ambiguous" if len(matches) > 1 else "unmatched")
        )
        manifest.append(
            {
                "observation_id": obs["observation_id"],
                "genome_id": gid,
                "antibiotic": obs["antibiotic"],
                "phenotype": obs["phenotype"],
                "label": 1 if obs["phenotype"] == "R" else 0,
                "mic_operator": obs.get("mic_operator"),
                "mic_value": obs.get("mic_value"),
                "mic_unit": obs.get("mic_unit"),
                "ast_method": obs.get("ast_method"),
                "interpretation_standard": obs.get("interpretation_standard"),
                "match_status": match_status,
                "assembly_accession": gmeta.get("assembly_accession"),
                "biosample_accession": gmeta.get("biosample_accession"),
                "bioproject_accession": gmeta.get("bioproject_accession"),
                "genome_length": gmeta.get("genome_length"),
                "contigs": gmeta.get("contigs"),
                "contig_n50": gmeta.get("contig_n50"),
                "gc_content": gmeta.get("gc_content"),
                "mlst": gmeta.get("mlst"),
                "isolation_country": gmeta.get("isolation_country"),
                "collection_year": gmeta.get("collection_year"),
            }
        )
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a binary S/R paired genome-metadata manifest from BV-BRC JSON."
    )
    parser.add_argument(
        "--amr-json",
        type=Path,
        default=Path("data/real_world/retrieved_metadata/bvbrc_genome_amr_taxon_573_limit_1000.json"),
        help="Path to downloaded BV-BRC genome_amr JSON snapshot.",
    )
    parser.add_argument(
        "--antibiotic",
        type=str,
        default="meropenem",
        help="Target antibiotic name (lowercase exact match, default: meropenem).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc"),
        help="Output directory for manifest JSON/TSV and summary.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print summary and genome API query URL without network access.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.amr_json.is_file():
        print(f"Error: AMR snapshot not found: {args.amr_json}", file=sys.stderr)
        return 1

    raw_rows = json.loads(args.amr_json.read_text(encoding="utf-8"))
    selected_obs, exclusions = select_binary_cohort(raw_rows, antibiotic=args.antibiotic)
    genome_ids = [r["isolate_id"] for r in selected_obs]

    n_s = sum(1 for r in selected_obs if r["phenotype"] == "S")
    n_r = sum(1 for r in selected_obs if r["phenotype"] == "R")

    if not genome_ids:
        print(f"No valid binary S/R observations found for antibiotic={args.antibiotic!r}")
        return 1

    query_url = build_bvbrc_genome_query_url(genome_ids)
    if args.dry_run:
        print(
            json.dumps(
                {
                    "status": "dry_run",
                    "antibiotic": args.antibiotic,
                    "selected_observations": len(selected_obs),
                    "class_counts": {"S": n_s, "R": n_r},
                    "genome_query_url": query_url,
                },
                indent=2,
            )
        )
        return 0

    request = urllib.request.Request(query_url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            genome_rows = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        print(f"Failed to fetch BV-BRC genome metadata: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    manifest = merge_cohort_manifest(selected_obs, genome_rows)
    n_matched = sum(1 for m in manifest if m["match_status"] == "matched")
    n_with_acc = sum(1 for m in manifest if m.get("assembly_accession"))
    n_with_mlst = sum(1 for m in manifest if m.get("mlst"))
    distinct_bioprojects = sorted(
        {m["bioproject_accession"] for m in manifest if m.get("bioproject_accession")}
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "cohort_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    if manifest:
        with (args.output_dir / "cohort_manifest.tsv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(manifest[0].keys()), delimiter="\t")
            writer.writeheader()
            writer.writerows(manifest)

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_amr_json": str(args.amr_json),
        "antibiotic": args.antibiotic,
        "selected_observations": len(selected_obs),
        "class_counts": {"S": n_s, "R": n_r},
        "matched_genomes": n_matched,
        "with_assembly_accession": n_with_acc,
        "with_mlst": n_with_mlst,
        "distinct_bioprojects": distinct_bioprojects,
        "excluded_count": len(exclusions),
    }
    (args.output_dir / "cohort_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
