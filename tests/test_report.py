import json

from amr_sentinel.report import save_report


def test_save_report(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    organism_result = {
        "identified": True,
        "organism": "Escherichia coli",
        "strain": "K-12 MG1655"
    }

    genome_result = [
        {
            "id": "NC_000913.3",
            "length": 4641652,
            "gc_content": 50.79,
            "ambiguous_bases": 0
        }
    ]

    qc_result = {
        "total_length": 4641652,
        "contig_count": 1,
        "n50": 4641652
    }

    report_path = save_report(
        organism_result,
        genome_result,
        qc_result,
        "data/ecoli_k12.fasta"
    )

    assert report_path.exists()

    with open(report_path, "r", encoding="utf-8") as file:
        report = json.load(file)

    assert report["program"] == "AMR Sentinel"
    assert report["organism"]["organism"] == "Escherichia coli"
    assert report["quality_control"]["n50"] == 4641652