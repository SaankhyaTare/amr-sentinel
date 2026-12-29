import csv
import re
import shutil
import subprocess
from pathlib import Path


def _find_quast_command():
    """Find QUAST in PATH or in a separate Conda environment."""

    # First check the active environment's PATH.
    command = shutil.which("quast.py") or shutil.which("quast")
    if command:
        return command

    # Then check common Conda environment locations.
    candidates = [
        Path.home() / "miniforge3/envs/quast/bin/quast.py",
        Path.home() / "miniconda3/envs/quast/bin/quast.py",
        Path.home() / "anaconda3/envs/quast/bin/quast.py",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    return None


def _get_quast_version(command):
    result = subprocess.run(
        [command, "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout or result.stderr).strip()
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)", output)
    return match.group(1) if match else (output or "unknown")


def _read_quast_report(report_path):
    """Read the standard two-column QUAST report.tsv output."""
    metrics = {}

    with open(report_path, "r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        rows = list(reader)

    if not rows:
        raise RuntimeError(f"QUAST produced an empty report: {report_path}")

    # QUAST report.tsv normally has one metric per row and one column per assembly.
    for row in rows:
        if len(row) >= 2:
            key = row[0].strip()
            value = row[1].strip()
            if key and key.lower() != "assembly":
                metrics[key] = value

    if not metrics:
        raise RuntimeError(
            f"Could not parse metrics from QUAST report: {report_path}"
        )

    return metrics


def run_quast(file_path, *, threads=4, output_root="reports/quast"):
    """
    Run QUAST on a nucleotide FASTA assembly.

    QUAST is an external optional dependency. If it is not installed, return
    a structured skipped result so the rest of AMR Sentinel can still run.
    """
    input_path = Path(file_path)

    if not input_path.is_file():
        raise FileNotFoundError(f"Genome file not found: {input_path}")

    if not isinstance(threads, int) or threads < 1:
        raise ValueError("threads must be a positive integer")

    command = _find_quast_command()

    if command is None:
        return {
            "tool": "QUAST",
            "status": "not_available",
            "message": (
                "QUAST was not found. Install it with "
                "'conda install -c bioconda quast'."
            ),
            "version": None,
            "output_directory": None,
            "metrics": {},
        }

    output_dir = Path(output_root) / input_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    version = _get_quast_version(command)

    result = subprocess.run(
        [
            command,
            str(input_path),
            "--output-dir", str(output_dir),
            "--threads", str(threads),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    report_path = output_dir / "report.tsv"

    if result.returncode != 0:
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(
            f"QUAST failed with exit code {result.returncode}: {details}"
        )

    if not report_path.is_file():
        raise RuntimeError(
            f"QUAST finished but report.tsv was not found in {output_dir}"
        )

    metrics = _read_quast_report(report_path)

    return {
        "tool": "QUAST",
        "status": "completed",
        "version": version,
        "output_directory": str(output_dir),
        "report_file": str(report_path),
        "threads": threads,
        "metrics": metrics,
    }
