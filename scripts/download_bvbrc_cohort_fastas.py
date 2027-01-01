"""Download nucleotide FASTA assemblies for a BV-BRC paired cohort manifest.

Derives the `genome_sequence` endpoint from `fetch_bvbrc_cohort_manifest.BVBRC_GENOME_API_BASE`
so BV-BRC-assembled records without a GenBank `assembly_accession` can still be
retrieved reproducibly by exact `genome_id`.

Saves files under the gitignored cohort directory, verifies FASTA headers, skips
existing downloads, and records SHA-256 checksums in `download_log.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from fetch_bvbrc_cohort_manifest import BVBRC_GENOME_API_BASE  # noqa: E402

BVBRC_SEQUENCE_API = BVBRC_GENOME_API_BASE.replace("/genome/", "/genome_sequence/")
USER_AGENT = "AMR-Sentinel-FASTA-Retriever/0.1 (research prototype)"


def calculate_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_sequence_fasta_url(genome_id: str, limit: int = 5000) -> str:
    cleaned = genome_id.strip()
    if not cleaned:
        raise ValueError("genome_id must not be empty")
    return (
        f"{BVBRC_SEQUENCE_API}?eq(genome_id,{cleaned})"
        f"&limit({limit})&http_accept=application/dna+fasta"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download BV-BRC nucleotide FASTAs for a cohort manifest."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc/cohort_manifest.json"),
        help="Path to cohort_manifest.json.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc/genomes"),
        help="Directory for downloaded .fna files.",
    )
    parser.add_argument(
        "--max-genomes",
        type=int,
        default=None,
        help="Optional cap on number of genomes to process (for quick testing).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-download even if the FASTA file already exists.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List planned downloads without making network requests.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.manifest.is_file():
        print(f"Error: manifest not found: {args.manifest}", file=sys.stderr)
        return 1

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    matched = [row for row in manifest if row.get("match_status") == "matched"]
    if args.max_genomes is not None:
        matched = matched[: args.max_genomes]

    print(f"Cohort matched entries to process: {len(matched)}")
    if args.dry_run:
        for row in matched[:5]:
            gid = row["genome_id"]
            print(f"  DRY RUN: {gid} -> {build_sequence_fasta_url(gid)}")
        if len(matched) > 5:
            print(f"  ... ({len(matched) - 5} more)")
        return 0

    args.output_dir.mkdir(parents=True, exist_ok=True)
    log_entries: list[dict[str, Any]] = []
    downloaded = 0
    skipped = 0
    failed = 0

    for idx, row in enumerate(matched, 1):
        gid = str(row["genome_id"]).strip()
        target = args.output_dir / f"{gid}.fna"
        url = build_sequence_fasta_url(gid)

        if target.exists() and target.stat().st_size > 0 and not args.overwrite:
            skipped += 1
            log_entries.append(
                {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "genome_id": gid,
                    "status": "skipped_existing",
                    "bytes": target.stat().st_size,
                    "sha256": calculate_sha256(target),
                }
            )
            continue

        print(f"[{idx}/{len(matched)}] Downloading {gid}...")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            failed += 1
            print(f"  FAILED: {type(exc).__name__}: {exc}")
            log_entries.append(
                {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "genome_id": gid,
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            continue

        if not data or not data.lstrip().startswith(b">"):
            failed += 1
            print(f"  FAILED: response for {gid} is empty or not valid FASTA")
            log_entries.append(
                {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "genome_id": gid,
                    "status": "failed_invalid_fasta",
                    "bytes": len(data),
                }
            )
            continue

        target.write_bytes(data)
        downloaded += 1
        log_entries.append(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "genome_id": gid,
                "status": "downloaded",
                "bytes": len(data),
                "sha256": calculate_sha256(target),
            }
        )

    log_path = args.output_dir.parent / "download_log.json"
    log_path.write_text(json.dumps(log_entries, indent=2) + "\n", encoding="utf-8")
    summary = {
        "total": len(matched),
        "downloaded": downloaded,
        "skipped": skipped,
        "failed": failed,
        "log_file": str(log_path),
    }
    print(json.dumps(summary, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
