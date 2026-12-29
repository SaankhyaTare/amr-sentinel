import csv

import pytest

from amr_sentinel.assembly_qc import run_quast, _read_quast_report


def test_quast_returns_not_available_when_missing(tmp_path, monkeypatch):
    fasta = tmp_path / "assembly.fasta"
    fasta.write_text(">contig\nATGC\n", encoding="utf-8")

    monkeypatch.setattr(
        "amr_sentinel.assembly_qc._find_quast_command",
        lambda: None
    )

    result = run_quast(fasta)

    assert result["tool"] == "QUAST"
    assert result["status"] == "not_available"
    assert result["metrics"] == {}


def test_quast_report_parser(tmp_path):
    report = tmp_path / "report.tsv"
    report.write_text(
        "# QUAST report\n"
        "Assembly\tassembly.fasta\n"
        "# contigs (>= 0 bp)\t12\n"
        "Largest contig\t450000\n"
        "Total length\t5100000\n"
        "GC (%)\t57.2\n"
        "N50\t320000\n",
        encoding="utf-8"
    )

    metrics = _read_quast_report(report)

    assert metrics["# contigs (>= 0 bp)"] == "12"
    assert metrics["Largest contig"] == "450000"
    assert metrics["Total length"] == "5100000"
    assert metrics["GC (%)"] == "57.2"
    assert metrics["N50"] == "320000"


def test_quast_rejects_missing_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_quast(tmp_path / "missing.fasta")


def test_quast_rejects_invalid_threads(tmp_path):
    fasta = tmp_path / "assembly.fasta"
    fasta.write_text(">contig\nATGC\n", encoding="utf-8")

    with pytest.raises(ValueError):
        run_quast(fasta, threads=0)
