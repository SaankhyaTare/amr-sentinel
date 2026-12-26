import json
import hashlib

import pytest

from amr_sentinel import __version__
from amr_sentinel.report import save_report


def create_test_input(tmp_path):

    fasta = tmp_path / "ecoli.fasta"

    fasta.write_text(
        ">test_genome\nATGCATGC\n",
        encoding="utf-8"
    )

    return fasta


def create_test_results():

    organism_result = {
        "identified": True,
        "organism": "Escherichia coli",
        "strain": "K-12 MG1655"
    }

    genome_result = [
        {
            "id": "NC_000913.3",
            "length": 8,
            "gc_content": 50.0,
            "ambiguous_bases": 0
        }
    ]

    qc_result = {
        "total_length": 8,
        "contig_count": 1,
        "n50": 8
    }

    return organism_result, genome_result, qc_result


def test_save_report(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta
    )

    assert report_path.exists()

    with open(report_path, "r", encoding="utf-8") as file:
        report = json.load(file)

    assert report["program"] == "AMR Sentinel"
    assert report["organism"]["organism"] == "Escherichia coli"
    assert report["quality_control"]["n50"] == 8


def test_report_contains_software_version(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta
    )

    report = json.load(open(report_path, encoding="utf-8"))

    assert report["provenance"]["amr_sentinel_version"] == __version__


def test_report_contains_sha256_checksum(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta
    )

    report = json.load(open(report_path, encoding="utf-8"))

    expected_hash = hashlib.sha256(
        fasta.read_bytes()
    ).hexdigest()

    assert report["provenance"]["input_file"]["sha256"] == expected_hash


def test_report_contains_knowledge_base_version(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta
    )

    report = json.load(open(report_path, encoding="utf-8"))

    assert (
        report["provenance"]["knowledge_base"]["version"]
        == "0.1.3"
    )


def test_report_contains_amrfinder_versions(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    amr_result = {
        "tool": "AMRFinderPlus",
        "software_version": "4.2.22",
        "database_version": "2026-10-29.1",
        "total_hits": 0,
        "hits": [],
        "interpretations": []
    }

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta,
        amr_result
    )

    report = json.load(open(report_path, encoding="utf-8"))

    assert report["provenance"]["amrfinderplus"]["software_version"] == "4.2.22"

    assert report["provenance"]["amrfinderplus"]["database_version"] == "2026-10-29.1"


def test_report_contains_amrfinder_analysis_settings(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    amr_result = {
        "tool": "AMRFinderPlus",
        "software_version": "4.2.22",
        "database_version": "2026-10-29.1",
        "input_files": {
            "nucleotide": "ecoli.fasta",
            "protein": "proteins.faa"
        },
        "annotation_format": "prokka",
        "plus_mode": True,
        "threads": 8,
        "total_hits": 0,
        "hits": [],
        "interpretations": []
    }

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta,
        amr_result
    )

    report = json.load(open(report_path, encoding="utf-8"))

    provenance = report["provenance"]["amrfinderplus"]

    assert provenance["input_files"] == {
        "nucleotide": "ecoli.fasta",
        "protein": "proteins.faa"
    }

    assert provenance["annotation_format"] == "prokka"
    assert provenance["plus_mode"] is True
    assert provenance["threads"] == 8


def test_report_has_schema_version(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    organism, genome, qc = create_test_results()

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta
    )

    report = json.load(open(report_path, encoding="utf-8"))

    assert report["report_version"] == "1.1"
    assert report["provenance"]["report_schema_version"] == "1.1"


@pytest.mark.parametrize(
    "organism_name,strain,amrfinder_group",
    [
        (
            "Klebsiella pneumoniae",
            "MGH 78578",
            "Klebsiella_pneumoniae"
        ),
        (
            "Staphylococcus aureus",
            "NCTC 8325",
            "Staphylococcus_aureus"
        ),
        (
            "Salmonella enterica",
            "serovar Typhimurium LT2",
            "Salmonella"
        ),
        (
            "Escherichia coli",
            "K-12 MG1655",
            "Escherichia"
        )
    ]
)
def test_report_supports_all_configured_organisms(
    tmp_path,
    monkeypatch,
    organism_name,
    strain,
    amrfinder_group
):

    monkeypatch.chdir(tmp_path)

    fasta = create_test_input(tmp_path)

    _, genome, qc = create_test_results()

    organism = {
        "identified": True,
        "organism": organism_name,
        "strain": strain,
        "kingdom": "Bacteria",
        "amrfinder_organism": amrfinder_group
    }

    amr_result = {
        "tool": "AMRFinderPlus",
        "software_version": "4.2.22",
        "database_version": "2026-10-29.1",
        "organism_group": amrfinder_group,
        "input_files": {
            "nucleotide": str(fasta)
        },
        "annotation_format": None,
        "plus_mode": False,
        "threads": 4,
        "total_hits": 0,
        "hits": [],
        "interpretations": []
    }

    report_path = save_report(
        organism,
        genome,
        qc,
        fasta,
        amr_result
    )

    report = json.loads(
        report_path.read_text(encoding="utf-8")
    )

    assert report["organism"]["organism"] == organism_name
    assert report["organism"]["strain"] == strain

    assert "provenance" in report
    assert "genome_analysis" in report
    assert "quality_control" in report
    assert "amr_detection" in report

    provenance = report["provenance"]
    amrfinder = provenance["amrfinderplus"]

    assert amrfinder["software_version"] == "4.2.22"
    assert amrfinder["database_version"] == "2026-10-29.1"
    assert amrfinder["threads"] == 4

    assert report["amr_detection"]["total_hits"] == 0


def test_report_rejects_missing_input(tmp_path):

    organism, genome, qc = create_test_results()

    missing_file = tmp_path / "missing.fasta"

    with pytest.raises(FileNotFoundError):
        save_report(
            organism,
            genome,
            qc,
            missing_file
        )