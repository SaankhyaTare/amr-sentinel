import json
import re
from pathlib import Path
from datetime import datetime, timezone


def save_report(
    organism_result,
    genome_result,
    qc_result,
    input_file,
    amr_result=None
):

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    organism_name = organism_result.get("organism", "unknown")

    organism_slug = re.sub(
        r"[^a-zA-Z0-9]+",
        "_",
        organism_name
    ).strip("_").lower()

    report = {
        "program": "AMR Sentinel",
        "report_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),

        "input_file": str(input_file),

        "organism": organism_result,

        "genome_analysis": genome_result,

        "quality_control": qc_result,

        "amr_detection": amr_result
    }

    output_directory = Path("reports")
    output_directory.mkdir(exist_ok=True)

    output_file = output_directory / (
        f"{organism_slug}_{timestamp}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return output_file