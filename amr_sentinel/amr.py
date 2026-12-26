import csv
import io
import shutil
import subprocess

from pathlib import Path


def run_amrfinder(
    file_path=None,
    organism=None,
    *,
    nucleotide_file=None,
    protein_file=None,
    gff_file=None,
    annotation_format=None,
    plus=False,
    threads=4
):
    """
    Run AMRFinderPlus with nucleotide, protein and/or GFF inputs.

    The original positional arguments remain supported:
        run_amrfinder("genome.fasta", "Escherichia")
    """

    # 1. Backward compatibility
    if file_path is not None:

        if nucleotide_file is not None:
            raise ValueError(
                "Use either file_path or nucleotide_file, not both."
            )

        nucleotide_file = file_path

    if not organism:
        raise ValueError("An organism group must be provided.")

    # 2. Validate input combinations
    if not nucleotide_file and not protein_file:
        raise ValueError(
            "At least one nucleotide or protein FASTA file is required."
        )

    if gff_file and not nucleotide_file:
        raise ValueError(
            "GFF input requires a nucleotide FASTA file."
        )

    if annotation_format and not gff_file:
        raise ValueError(
            "Annotation format requires a GFF file."
        )

    if threads < 1:
        raise ValueError("Threads must be at least 1.")

    input_files = {}

    for name, path in {
        "nucleotide": nucleotide_file,
        "protein": protein_file,
        "gff": gff_file
    }.items():

        if path is not None:

            path = Path(path)

            if not path.is_file():
                raise FileNotFoundError(
                    f"{name.capitalize()} input file not found: {path}"
                )

            input_files[name] = str(path)

    # 3. Check AMRFinderPlus installation
    executable = shutil.which("amrfinder")

    if executable is None:
        raise RuntimeError(
            "AMRFinderPlus was not found. "
            "Make sure its Conda environment is activated."
        )

    # 4. Retrieve software and database versions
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

    # 5. Construct command
    command = [executable]

    if nucleotide_file:
        command.extend(["-n", input_files["nucleotide"]])

    if protein_file:
        command.extend(["-p", input_files["protein"]])

    if gff_file:
        command.extend(["-g", input_files["gff"]])

    if annotation_format:
        command.extend(["-a", annotation_format])

    command.extend([
        "-O", organism,
        "--threads", str(threads)
    ])

    if plus:
        command.append("--plus")

    # 6. Execute AMRFinderPlus
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True
    )

    # 7. Parse TSV output
    reader = csv.DictReader(
        io.StringIO(result.stdout),
        delimiter="\t"
    )

    hits = list(reader)

    # 8. Return structured results
    return {
        "tool": "AMRFinderPlus",
        "software_version": software_version,
        "database_version": database_version,
        "organism_group": organism,
        "input_files": input_files,
        "annotation_format": annotation_format,
        "plus_mode": plus,
        "threads": threads,
        "total_hits": len(hits),
        "hits": hits
    }