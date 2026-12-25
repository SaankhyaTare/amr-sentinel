from amr_sentinel.amr import run_amrfinder


def test_amrfinder_returns_correct_structure():

    result = run_amrfinder(
        "data/ecoli_k12.fasta",
        "Escherichia"
    )

    assert result["tool"] == "AMRFinderPlus"
    assert result["organism_group"] == "Escherichia"
    assert "software_version" in result
    assert "database_version" in result
    assert "total_hits" in result
    assert "hits" in result


def test_amrfinder_versions_are_valid():

    result = run_amrfinder(
        "data/ecoli_k12.fasta",
        "Escherichia"
    )

    assert result["software_version"]
    assert result["database_version"]


def test_amrfinder_hits_are_list():

    result = run_amrfinder(
        "data/ecoli_k12.fasta",
        "Escherichia"
    )

    assert isinstance(result["hits"], list)
    assert result["total_hits"] == len(result["hits"])