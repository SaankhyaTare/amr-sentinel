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


def create_test_fasta(tmp_path):

    fasta = tmp_path / "test.fasta"
    fasta.write_text(">test\nATGCATGC\n")

    return fasta


def setup_mock_amrfinder(monkeypatch, output=AMRFINDER_OUTPUT):

    def fake_run(command, capture_output, text, check):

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


def test_amrfinder_returns_correct_structure(tmp_path, monkeypatch):

    fasta = create_test_fasta(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(fasta, "Escherichia")

    assert result["tool"] == "AMRFinderPlus"
    assert result["organism_group"] == "Escherichia"
    assert "software_version" in result
    assert "database_version" in result
    assert "total_hits" in result
    assert "hits" in result


def test_amrfinder_versions_are_correct(tmp_path, monkeypatch):

    fasta = create_test_fasta(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(fasta, "Escherichia")

    assert result["software_version"] == "4.2.22"
    assert result["database_version"] == "2026-10-29.1"


def test_amrfinder_parses_hits_correctly(tmp_path, monkeypatch):

    fasta = create_test_fasta(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(fasta, "Escherichia")

    assert result["total_hits"] == 2
    assert result["hits"][0]["Element symbol"] == "blaTEM"
    assert result["hits"][1]["Element symbol"] == "fosA"


def test_amrfinder_preserves_detection_methods(tmp_path, monkeypatch):

    fasta = create_test_fasta(tmp_path)
    setup_mock_amrfinder(monkeypatch)

    result = run_amrfinder(fasta, "Escherichia")

    assert result["hits"][0]["Method"] == "EXACTX"
    assert result["hits"][1]["Method"] == "BLASTX"


def test_amrfinder_handles_no_hits(tmp_path, monkeypatch):

    fasta = create_test_fasta(tmp_path)
    setup_mock_amrfinder(
        monkeypatch,
        output="Element symbol\tMethod\tClass\tSubclass\n"
    )

    result = run_amrfinder(fasta, "Escherichia")

    assert result["total_hits"] == 0
    assert result["hits"] == []


def test_amrfinder_rejects_missing_file(tmp_path, monkeypatch):

    missing_file = tmp_path / "missing.fasta"

    with pytest.raises(FileNotFoundError):
        run_amrfinder(missing_file, "Escherichia")


def test_amrfinder_rejects_missing_installation(tmp_path, monkeypatch):

    fasta = create_test_fasta(tmp_path)

    monkeypatch.setattr(
        amr_module.shutil,
        "which",
        lambda name: None
    )

    with pytest.raises(RuntimeError, match="not found"):
        run_amrfinder(fasta, "Escherichia")


def test_amrfinder_rejects_missing_version_information(
    tmp_path,
    monkeypatch
):

    fasta = create_test_fasta(tmp_path)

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
        run_amrfinder(fasta, "Escherichia")