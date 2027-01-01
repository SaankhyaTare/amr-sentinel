from amr_sentinel.organism import identify_organism


def test_identify_ecoli(tmp_path):
    fasta = tmp_path / "synthetic.fasta"
    fasta.write_text(">NC_000913.3\nATGC\n", encoding="utf-8")
    result = identify_organism(fasta)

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


def test_identify_staphylococcus_aureus(tmp_path):
    fasta = tmp_path / "staph.fasta"

    fasta.write_text(
        ">NC_007795.1\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is True
    assert result["organism"] == "Staphylococcus aureus"
    assert result["taxid"] == 93061


def test_identify_klebsiella_pneumoniae(tmp_path):
    fasta = tmp_path / "klebsiella.fasta"

    fasta.write_text(
        ">NC_009648.1\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is True
    assert result["organism"] == "Klebsiella pneumoniae"
    assert result["taxid"] == 272620
def test_identify_salmonella(tmp_path):
    fasta = tmp_path / "salmonella.fasta"

    fasta.write_text(
        ">NC_003197.2\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is True
    assert result["organism"] == "Salmonella enterica"
    assert result["strain"] == "serovar Typhimurium LT2"
    assert result["taxid"] == 99287
def test_mixed_organisms(tmp_path):
    fasta = tmp_path / "mixed.fasta"

    fasta.write_text(
        ">NC_000913.3\n"
        "ATGCGTACGTAG\n"
        ">NC_007795.1\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is False
def test_known_and_unknown_accession(tmp_path):
    fasta = tmp_path / "known_unknown.fasta"

    fasta.write_text(
        ">NC_000913.3\n"
        "ATGCGTACGTAG\n"
        ">UNKNOWN_123\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is False
def test_identify_ecoli_with_refseq_header(tmp_path):
    fasta = tmp_path / "ecoli_refseq.fasta"

    fasta.write_text(
        ">ref|NC_000913.3| Escherichia coli K-12 MG1655\n"
        "ATGCGTACGTAG\n"
    )

    result = identify_organism(fasta)

    assert result["identified"] is True
    assert result["organism"] == "Escherichia coli"
    assert result["taxid"] == 511145