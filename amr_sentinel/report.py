import json
import re
import hashlib

from pathlib import Path
from datetime import datetime, timezone

from amr_sentinel import __version__
from amr_sentinel.assembly_interpretation import interpret_assembly_quality
from amr_sentinel.amr_interpretation import load_knowledge_base


REPORT_VERSION = "1.3"


def calculate_sha256(file_path):
    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


def save_report(
    organism_result,
    genome_result,
    qc_result,
    input_file,
    amr_result=None,
    assembly_quality_result=None,
    *,
    assembly_thresholds=None,
):
    input_path = Path(input_file)

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Input genome file not found: {input_path}"
        )

    timestamp = datetime.now(timezone.utc)
    timestamp_slug = timestamp.strftime("%Y%m%d_%H%M%S_%f")

    organism_name = organism_result.get("organism", "unknown")
    organism_slug = re.sub(
        r"[^a-zA-Z0-9]+",
        "_",
        organism_name
    ).strip("_").lower()

    amr_result = amr_result or {}
    assembly_quality_result = assembly_quality_result or {}

    assembly_interpretation = interpret_assembly_quality(
        assembly_quality_result, thresholds=assembly_thresholds
    )

    knowledge_base = load_knowledge_base()

    provenance = {
        "amr_sentinel_version": __version__,
        "report_schema_version": REPORT_VERSION,
        "analysis_timestamp_utc": timestamp.isoformat(),
        "input_file": {
            "path": str(input_path),
            "sha256": calculate_sha256(input_path)
        },
        "amrfinderplus": {
            "software_version": amr_result.get("software_version"),
            "database_version": amr_result.get("database_version"),
            "input_files": amr_result.get("input_files", {}),
            "annotation_format": amr_result.get("annotation_format"),
            "plus_mode": amr_result.get("plus_mode", False),
            "threads": amr_result.get("threads", 4)
        },
        "quast": {
            "version": assembly_quality_result.get("version"),
            "status": assembly_quality_result.get(
                "status",
                "not_run"
            )
        },
        "knowledge_base": {
            "name": "AMR Sentinel AMR Annotations",
            "version": knowledge_base["version"]
        }
    }

    report = {
        "program": "AMR Sentinel",
        "report_version": REPORT_VERSION,
        "generated_at": timestamp.isoformat(),
        "provenance": provenance,
        "organism": organism_result,
        "genome_analysis": genome_result,
        "quality_control": qc_result,
        "assembly_quality": assembly_quality_result,
        "assembly_interpretation": assembly_interpretation,
        "amr_detection": amr_result
    }

    output_directory = Path("reports")
    output_directory.mkdir(exist_ok=True)

    output_file = output_directory / (
        f"{organism_slug}_{timestamp_slug}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return output_file
