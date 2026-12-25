import json
from pathlib import Path
from datetime import datetime, timezone


def save_report(organism_result, genome_result, qc_result, input_file):

    report = {
        "program": "AMR Sentinel",
        "report_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),

        "input_file": str(input_file),

        "organism": organism_result,

        "genome_analysis": genome_result,

        "quality_control": qc_result
    }

    output_directory = Path("reports")
    output_directory.mkdir(exist_ok=True)

    output_file = output_directory / "analysis_report.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return output_file