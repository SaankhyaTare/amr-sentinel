import csv
import io
import shutil
import subprocess
from pathlib import Path


def run_amrfinder(file_path, organism):

    file_path = Path(file_path)

    # 1. Validate input file
    if not file_path.exists():
        raise FileNotFoundError(
            f"FASTA file not found: {file_path}"
        )

    # 2. Check AMRFinderPlus installation
    executable = shutil.which("amrfinder")

    if executable is None:
        raise RuntimeError(
            "AMRFinderPlus was not found. "
            "Make sure its Conda environment is activated."
        )

    # 3. Retrieve software and database versions
    version_result = subprocess.run(
        [executable, "--database_version"],
        capture_output=True,
        text=True,
        check=True
    )

    software_version = None
    database_version = None

    for line in version_result.stdout.splitlines():

        if line.startswith("Software version:"):
            software_version = line.split(":", 1)[1].strip()

        elif line.startswith("Database version:"):
            database_version = line.split(":", 1)[1].strip()

    if not software_version or not database_version:
        raise RuntimeError(
            "Could not retrieve AMRFinderPlus version information."
        )

    # 4. Construct AMRFinderPlus command
    command = [
        executable,
        "-n", str(file_path),
        "-O", organism
    ]

    # 5. Execute AMRFinderPlus
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True
    )

    # 6. Parse tab-separated output
    reader = csv.DictReader(
        io.StringIO(result.stdout),
        delimiter="\t"
    )

    hits = list(reader)

    # 7. Return structured results
    return {
        "tool": "AMRFinderPlus",
        "software_version": software_version,
        "database_version": database_version,
        "organism_group": organism,
        "total_hits": len(hits),
        "hits": hits
    }