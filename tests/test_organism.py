from amr_sentinel.organism import identify_organism


def test_identify_ecoli():

    result = identify_organism("data/ecoli_k12.fasta")

    assert result["identified"] is True
    assert result["organism"] == "Escherichia coli"
    assert result["strain"] == "K-12 MG1655"
    assert result["taxid"] == 511145


def test_unknown_organism(tmp_path):

    fasta = tmp_path / "unknown.fasta"

    fasta.write_text(
        ">UNKNOWN_123\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is False


def test_empty_fasta(tmp_path):

    fasta = tmp_path / "empty.fasta"
    fasta.write_text("")

    try:
        identify_organism(fasta)
        assert False, "Expected ValueError"
    except ValueError:
        pass