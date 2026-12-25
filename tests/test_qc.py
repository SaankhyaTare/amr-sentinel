
from amr_sentinel.qc import analyse_qc


def test_qc_metrics(tmp_path):
    fasta = tmp_path / "test.fasta"

    fasta.write_text(
        ">contig_1\n"
        "ATGC\n"
        ">contig_2\n"
        "GGCC\n"
    )

    report = analyse_qc(fasta)

    assert report["total_length"] == 8
    assert report["contig_count"] == 2
    assert report["A"] == 1
    assert report["T"] == 1
    assert report["G"] == 3
    assert report["C"] == 3
    assert report["gc_content"] == 75.0
    assert report["n50"] == 4

