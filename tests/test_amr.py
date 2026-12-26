import subprocess

import pytest

import amr_sentinel.amr as amr_module
from amr_sentinel.amr import run_amrfinder


VERSION_OUTPUT = """
Software version: 4.2.22
Database directory: /test/database
Database version: 2026-10-29.1
"""

AMRFINDER_OUTPUT = (
    "Element symbol\tMethod\tClass\tSubclass\n"
    "blaTEM\tEXACTX\tBETA-LACTAM\t\n"
    "fosA\tBLASTX\tFOSFOMYCIN\t\n"
)


def create_test_files(tmp_path):

    nucleotide = tmp_path / "test.fasta"
    protein = tmp_path / "proteins.faa"
    gff = tmp_path / "annotations.gff"

    nucleotide.write_text(">test\nATGCATGC\n")
    protein.write_text(">protein1\nMKKLL\n")
    gff.write_text(
        "test\tProkka\tCDS\t1\t8\t.\t+\t0\tName=protein1\n"
    )

    return nucleotide, protein, gff


def setup_mock_amrfinder(monkeypatch, output=AMRFINDER_OUTPUT):

    executed_commands = []

    def fake_run(command, capture_output, text, check):

        executed_commands.append(command)

        if "--database_version" in command:

            return subprocess.CompletedProcess(
                command,
                0,
                stdout=VERSION_OUTPUT,
                stderr=""
            )

        return subprocess.CompletedProcess(
            command,
            0,
            stdout=output,
            stderr=""
        )

    monkeypatch.setattr(
        amr_module.shutil,
        "which",
        lambda name: "/usr/bin/amrfinder"
    )

    monkeypatch.setattr(
        amr_module.subprocess,
        "run",
        fake_run
    )

    return executed_commands


def test_amrfinder_returns_correct_structure(tmp_path, monkeypatch):

    nucleotide, _, _ = create_test_files(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(nucleotide, "Escherichia")

    assert result["tool"] == "AMRFinderPlus"
    assert result["organism_group"] == "Escherichia"
    assert result["software_version"] == "4.2.22"
    assert result["database_version"] == "2026-10-29.1"
    assert result["total_hits"] == 2
    assert len(result["hits"]) == 2


def test_amrfinder_parses_hits_correctly(tmp_path, monkeypatch):

    nucleotide, _, _ = create_test_files(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(nucleotide, "Escherichia")

    assert result["hits"][0]["Element symbol"] == "blaTEM"
    assert result["hits"][1]["Element symbol"] == "fosA"


def test_amrfinder_preserves_detection_methods(tmp_path, monkeypatch):

    nucleotide, _, _ = create_test_files(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(nucleotide, "Escherichia")

    assert result["hits"][0]["Method"] == "EXACTX"
    assert result["hits"][1]["Method"] == "BLASTX"


def test_amrfinder_handles_no_hits(tmp_path, monkeypatch):

    nucleotide, _, _ = create_test_files(tmp_path)

    setup_mock_amrfinder(
        monkeypatch,
        output="Element symbol\tMethod\tClass\tSubclass\n"
    )

    result = run_amrfinder(nucleotide, "Escherichia")

    assert result["total_hits"] == 0
    assert result["hits"] == []


def test_amrfinder_supports_protein_input(tmp_path, monkeypatch):

    _, protein, _ = create_test_files(tmp_path)

    commands = setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(
        protein_file=protein,
        organism="Escherichia"
    )

    analysis_command = commands[1]

    assert "-p" in analysis_command
    assert str(protein) in analysis_command
    assert result["input_files"]["protein"] == str(protein)


def test_amrfinder_supports_nucleotide_and_protein(
    tmp_path,
    monkeypatch
):

    nucleotide, protein, _ = create_test_files(tmp_path)

    commands = setup_mock_amrfinder(monkeypatch)

    run_amrfinder(
        nucleotide_file=nucleotide,
        protein_file=protein,
        organism="Escherichia"
    )

    analysis_command = commands[1]

    assert "-n" in analysis_command
    assert "-p" in analysis_command


def test_amrfinder_supports_gff_input(tmp_path, monkeypatch):

    nucleotide, _, gff = create_test_files(tmp_path)

    commands = setup_mock_amrfinder(monkeypatch)

    run_amrfinder(
        nucleotide_file=nucleotide,
        gff_file=gff,
        organism="Escherichia"
    )

    analysis_command = commands[1]

    assert "-n" in analysis_command
    assert "-g" in analysis_command


def test_amrfinder_supports_annotation_format(
    tmp_path,
    monkeypatch
):

    nucleotide, _, gff = create_test_files(tmp_path)

    commands = setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(
        nucleotide_file=nucleotide,
        gff_file=gff,
        organism="Escherichia",
        annotation_format="prokka"
    )

    analysis_command = commands[1]

    assert "-a" in analysis_command
    assert "prokka" in analysis_command
    assert result["annotation_format"] == "prokka"


def test_amrfinder_supports_plus_mode(tmp_path, monkeypatch):

    nucleotide, _, _ = create_test_files(tmp_path)

    commands = setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(
        nucleotide_file=nucleotide,
        organism="Escherichia",
        plus=True
    )

    assert "--plus" in commands[1]
    assert result["plus_mode"] is True


def test_amrfinder_supports_threads(tmp_path, monkeypatch):

    nucleotide, _, _ = create_test_files(tmp_path)

    commands = setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(
        nucleotide_file=nucleotide,
        organism="Escherichia",
        threads=8
    )

    assert "--threads" in commands[1]
    assert "8" in commands[1]
    assert result["threads"] == 8


def test_amrfinder_preserves_old_positional_arguments(
    tmp_path,
    monkeypatch
):

    nucleotide, _, _ = create_test_files(tmp_path)

    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(
        str(nucleotide),
        "Escherichia"
    )

    assert result["total_hits"] == 2


def test_amrfinder_rejects_missing_file(tmp_path):

    missing = tmp_path / "missing.fasta"

    with pytest.raises(FileNotFoundError):
        run_amrfinder(missing, "Escherichia")


def test_amrfinder_rejects_no_sequence_input():

    with pytest.raises(ValueError, match="At least one"):
        run_amrfinder(organism="Escherichia")


def test_amrfinder_rejects_gff_without_nucleotide(
    tmp_path
):

    _, protein, gff = create_test_files(tmp_path)

    with pytest.raises(ValueError, match="requires a nucleotide"):

        run_amrfinder(
            protein_file=protein,
            gff_file=gff,
            organism="Escherichia"
        )


def test_amrfinder_rejects_annotation_format_without_gff(
    tmp_path
):

    nucleotide, _, _ = create_test_files(tmp_path)

    with pytest.raises(ValueError, match="requires a GFF"):

        run_amrfinder(
            nucleotide_file=nucleotide,
            organism="Escherichia",
            annotation_format="prokka"
        )


def test_amrfinder_rejects_invalid_threads(tmp_path):

    nucleotide, _, _ = create_test_files(tmp_path)

    with pytest.raises(ValueError, match="at least 1"):

        run_amrfinder(
            nucleotide_file=nucleotide,
            organism="Escherichia",
            threads=0
        )


def test_amrfinder_rejects_missing_installation(
    tmp_path,
    monkeypatch
):

    nucleotide, _, _ = create_test_files(tmp_path)

    monkeypatch.setattr(
        amr_module.shutil,
        "which",
        lambda name: None
    )

    with pytest.raises(RuntimeError, match="not found"):
        run_amrfinder(nucleotide, "Escherichia")


def test_amrfinder_rejects_missing_version_information(
    tmp_path,
    monkeypatch
):

    nucleotide, _, _ = create_test_files(tmp_path)

    def fake_run(command, capture_output, text, check):

        return subprocess.CompletedProcess(
            command,
            0,
            stdout="Incomplete version information\n",
            stderr=""
        )

    monkeypatch.setattr(
        amr_module.shutil,
        "which",
        lambda name: "/usr/bin/amrfinder"
    )

    monkeypatch.setattr(
        amr_module.subprocess,
        "run",
        fake_run
    )

    with pytest.raises(RuntimeError, match="version information"):
        run_amrfinder(nucleotide, "Escherichia")