"""Reproducible metadata retrieval utility for AMR Sentinel PREDICT.

Supports fetching small, bounded metadata snapshots from:
  1. BV-BRC `genome_amr` RQL API (strictly filtered to `evidence="Laboratory Method"`,
     optionally filtered to a specific `--antibiotic`).
  2. NCBI E-utilities BioSample `esearch` summary for a BioProject with `antibiogram[filter]`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BVBRC_GENOME_AMR_BASE = "https://www.bv-brc.org/api/genome_amr/"
NCBI_ESEARCH_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
DEFAULT_OUTPUT_DIR = Path("data/real_world/retrieved_metadata")
DEFAULT_USER_AGENT = "AMR-Sentinel-Metadata-Retriever/0.1 (research prototype)"


def calculate_sha256(file_path: Path) -> str:
    """Return the hex SHA-256 checksum for an existing file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_bvbrc_url(
    taxon_id: int,
    limit: int,
    *,
    antibiotic: str | None = None,
) -> str:
    """Build a bounded BV-BRC RQL URL filtered to laboratory AST evidence only."""
    if taxon_id <= 0:
        raise ValueError(f"taxon_id must be a positive integer, got {taxon_id}")
    if not (1 <= limit <= 10000):
        raise ValueError(f"limit must be between 1 and 10000, got {limit}")

    select_fields = ",".join(
        [
            "genome_id",
            "genome_name",
            "taxon_id",
            "antibiotic",
            "resistant_phenotype",
            "measurement",
            "measurement_sign",
            "measurement_unit",
            "laboratory_typing_method",
            "testing_standard",
            "evidence",
        ]
    )
    filters = [f"eq(taxon_id,{taxon_id})", "eq(evidence,Laboratory%20Method)"]
    if antibiotic and antibiotic.strip():
        abx_encoded = urllib.parse.quote(antibiotic.strip().lower(), safe="")
        filters.append(f"eq(antibiotic,{abx_encoded})")

    query = (
        "&".join(filters)
        + f"&select({select_fields})"
        + f"&limit({limit})"
        + "&http_accept=application/json"
    )
    return f"{BVBRC_GENOME_AMR_BASE}?{query}"


def build_ncbi_biosample_url(bioproject: str, retmax: int) -> str:
    """Build an NCBI E-utilities esearch URL for BioSamples with antibiogram data."""
    accession = bioproject.strip()
    if not accession:
        raise ValueError("bioproject accession must not be empty")
    if not (1 <= retmax <= 10000):
        raise ValueError(f"retmax must be between 1 and 10000, got {retmax}")

    term = f"{accession}[BioProject] AND antibiogram[filter]"
    params = urllib.parse.urlencode(
        {
            "db": "biosample",
            "term": term,
            "retmode": "json",
            "retmax": str(retmax),
        }
    )
    return f"{NCBI_ESEARCH_BASE}?{params}"


def append_retrieval_log(log_path: Path, entry: dict[str, Any]) -> None:
    """Append a provenance record to retrieval_log.json."""
    records: list[dict[str, Any]] = []
    if log_path.exists():
        loaded = json.loads(log_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            records = loaded
    records.append(entry)
    log_path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def fetch_to_file(
    *,
    url: str,
    output_file: Path,
    source_name: str,
    accession_or_filter: str,
    output_dir: Path,
    dry_run: bool = False,
    overwrite: bool = False,
    timeout: int = 30,
) -> dict[str, Any]:
    """Fetch URL bytes to output_file with duplicate-skip and integrity logging."""
    timestamp_utc = datetime.now(timezone.utc).isoformat()
    log_path = output_dir / "retrieval_log.json"

    record: dict[str, Any] = {
        "timestamp_utc": timestamp_utc,
        "source": source_name,
        "accession_or_filter": accession_or_filter,
        "url": url,
        "output_file": str(output_file),
        "status": "planned",
        "sha256": None,
        "bytes": None,
        "error": None,
    }

    if dry_run:
        record["status"] = "dry_run"
        return record

    output_dir.mkdir(parents=True, exist_ok=True)

    if output_file.exists() and not overwrite:
        record["status"] = "skipped_existing"
        record["bytes"] = output_file.stat().st_size
        record["sha256"] = calculate_sha256(output_file)
        append_retrieval_log(log_path, record)
        return record

    request = urllib.request.Request(
        url,
        headers={"User-Agent": DEFAULT_USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
            http_status = getattr(response, "status", 200)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        record["status"] = "failed"
        record["error"] = f"{type(exc).__name__}: {exc}"
        append_retrieval_log(log_path, record)
        return record

    try:
        json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        record["status"] = "failed_invalid_json"
        record["error"] = f"{type(exc).__name__}: {exc}"
        append_retrieval_log(log_path, record)
        return record

    output_file.write_bytes(payload)
    record["status"] = "downloaded"
    record["http_status"] = http_status
    record["bytes"] = len(payload)
    record["sha256"] = calculate_sha256(output_file)
    append_retrieval_log(log_path, record)
    return record


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Retrieve bounded, laboratory-verified AMR metadata snapshots."
    )
    parser.add_argument(
        "--source",
        choices=("bvbrc_amr", "ncbi_biosample"),
        required=True,
        help="Target public metadata API.",
    )
    parser.add_argument(
        "--taxon-id",
        type=int,
        default=573,
        help="NCBI taxon ID for BV-BRC queries (default: 573 = Klebsiella pneumoniae).",
    )
    parser.add_argument(
        "--antibiotic",
        type=str,
        default=None,
        help="Optional lowercase antibiotic filter for BV-BRC (e.g., meropenem).",
    )
    parser.add_argument(
        "--bioproject",
        type=str,
        default="PRJNA376414",
        help="NCBI BioProject accession for ncbi_biosample queries.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum records to request (1-10000; default: 100).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for raw metadata downloads and retrieval_log.json.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-download even if the target output file already exists.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the planned request and provenance record without network access.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.source == "bvbrc_amr":
        url = build_bvbrc_url(args.taxon_id, args.limit, antibiotic=args.antibiotic)
        abx_slug = f"_{args.antibiotic.strip().lower().replace('/', '_')}" if args.antibiotic else ""
        filename = f"bvbrc_genome_amr_taxon_{args.taxon_id}{abx_slug}_limit_{args.limit}.json"
        accession_or_filter = (
            f"taxon_id={args.taxon_id},evidence=Laboratory Method"
            + (f",antibiotic={args.antibiotic.strip().lower()}" if args.antibiotic else "")
        )
    else:
        url = build_ncbi_biosample_url(args.bioproject, args.limit)
        filename = f"ncbi_biosample_antibiogram_{args.bioproject}_limit_{args.limit}.json"
        accession_or_filter = f"{args.bioproject}[BioProject] AND antibiogram[filter]"

    result = fetch_to_file(
        url=url,
        output_file=args.output_dir / filename,
        source_name=args.source,
        accession_or_filter=accession_or_filter,
        output_dir=args.output_dir,
        dry_run=args.dry_run,
        overwrite=args.overwrite,
    )
    print(json.dumps(result, indent=2))
    if result["status"] in ("downloaded", "skipped_existing", "dry_run"):
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
