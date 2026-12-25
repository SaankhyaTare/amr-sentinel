
from pathlib import Path
import pytest

from amr_sentinel.genome import analyse_genome


def test_genome_analysis(tmp_path):
    fasta = tmp_path / "test.fasta"

    fasta.write_text(
        ">test_sequence\n"
        "ATGCATGC\n"
    )

    results = analyse_genome(fasta)

    assert len(results) == 1
    assert results[0]["id"] == "test_sequence"
    assert results[0]["length"] == 8
    assert results[0]["gc_content"] == 50.0
    assert results[0]["ambiguous_bases"] == 0


def test_invalid_sequence(tmp_path):
    fasta = tmp_path / "invalid.fasta"

    fasta.write_text(
        ">invalid_sequence\n"
        "ATGCXYZ\n"
    )

    with pytest.raises(ValueError):
        analyse_genome(fasta)


def test_missing_file():
    with pytest.raises(FileNotFoundError):
        analyse_genome("does_not_exist.fasta")
