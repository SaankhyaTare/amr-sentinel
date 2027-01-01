"""Extract deterministic AMRFinderPlus features for a paired cohort using DETECT.

Reuses `amr_sentinel.amr.run_amrfinder()` and
`amr_sentinel.predict.extract_features_from_report()` so PREDICT never creates
a duplicate AMR annotation pipeline.

Caches per-genome JSON outputs so interrupted runs resume cleanly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from amr_sentinel.amr import run_amrfinder  # noqa: E402
from amr_sentinel.predict import extract_features_from_report  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run AMRFinderPlus via DETECT and build paired_features.json."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc/cohort_manifest.json"),
    )
    parser.add_argument(
        "--genomes-dir",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc/genomes"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc"),
    )
    parser.add_argument(
        "--organism",
        type=str,
        default="Klebsiella_pneumoniae",
        help="AMRFinderPlus --organism value.",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=2,
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.manifest.is_file():
        print(f"Error: manifest not found: {args.manifest}", file=sys.stderr)
        return 1

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    cache_dir = args.output_dir / "amr_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    paired_records: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []

    for idx, row in enumerate(manifest, 1):
        gid = str(row["genome_id"]).strip()
        fasta_path = args.genomes_dir / f"{gid}.fna"
        if not fasta_path.is_file():
            failures.append({"genome_id": gid, "error": f"missing_fasta:{fasta_path}"})
            continue

        cache_file = cache_dir / f"{gid}.json"
        if cache_file.is_file():
            amr_result = json.loads(cache_file.read_text(encoding="utf-8"))
        else:
            print(f"[{idx}/{len(manifest)}] Running AMRFinderPlus on {gid}...")
            try:
                amr_result = run_amrfinder(
                    nucleotide_file=fasta_path,
                    organism=args.organism,
                    threads=args.threads,
                )
            except Exception as exc:
                print(f"  FAILED: {exc}")
                failures.append({"genome_id": gid, "error": str(exc)})
                continue
            cache_file.write_text(json.dumps(amr_result, indent=2) + "\n", encoding="utf-8")

        report_stub = {
            "report_version": "1.3",
            "organism": {"organism": args.organism.replace("_", " ")},
            "provenance": {
                "amrfinderplus": {
                    "software_version": amr_result.get("software_version"),
                    "database_version": amr_result.get("database_version"),
                }
            },
            "quality_control": {
                "total_length": row.get("genome_length"),
                "contig_count": row.get("contigs"),
                "n50": row.get("contig_n50"),
                "gc_content": row.get("gc_content"),
            },
            "genome_analysis": [],
            "amr_detection": amr_result,
        }
        features = extract_features_from_report(report_stub)
        paired_records.append(
            {
                "observation_id": row["observation_id"],
                "genome_id": gid,
                "isolate_id": gid,
                "bioproject_accession": row.get("bioproject_accession"),
                "mlst": row.get("mlst"),
                "antibiotic": row["antibiotic"],
                "phenotype": row["phenotype"],
                "label": row["label"],
                "mic_operator": row.get("mic_operator"),
                "mic_value": row.get("mic_value"),
                "ast_method": row.get("ast_method"),
                "interpretation_standard": row.get("interpretation_standard"),
                "feature_schema_version": features["feature_schema_version"],
                "amr_features": features["amr_features"],
                "qc_features": features["qc_features"],
                "feature_metadata": features["metadata"],
            }
        )

    out_path = args.output_dir / "paired_features.json"
    out_path.write_text(json.dumps(paired_records, indent=2) + "\n", encoding="utf-8")
    summary = {
        "total_manifest_rows": len(manifest),
        "paired_feature_records": len(paired_records),
        "failures": len(failures),
        "output_file": str(out_path),
    }
    print(json.dumps(summary, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
