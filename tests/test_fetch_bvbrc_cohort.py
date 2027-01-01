import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import fetch_bvbrc_cohort_manifest as cohort  # noqa: E402


def test_select_binary_cohort_excludes_intermediate_and_other_drugs():
    raw_rows = [
        {
            "genome_id": "573.1",
            "genome_name": "Klebsiella pneumoniae A",
            "evidence": "Laboratory Method",
            "antibiotic": "meropenem",
            "resistant_phenotype": "Susceptible",
            "laboratory_typing_method": "Broth dilution",
        },
        {
            "genome_id": "573.2",
            "genome_name": "Klebsiella pneumoniae B",
            "evidence": "Laboratory Method",
            "antibiotic": "meropenem",
            "resistant_phenotype": "Resistant",
            "laboratory_typing_method": "Broth dilution",
        },
        {
            "genome_id": "573.3",
            "genome_name": "Klebsiella pneumoniae C",
            "evidence": "Laboratory Method",
            "antibiotic": "meropenem",
            "resistant_phenotype": "Intermediate",
            "laboratory_typing_method": "Broth dilution",
        },
        {
            "genome_id": "573.4",
            "genome_name": "Klebsiella pneumoniae D",
            "evidence": "Laboratory Method",
            "antibiotic": "gentamicin",
            "resistant_phenotype": "Resistant",
            "laboratory_typing_method": "Broth dilution",
        },
    ]
    selected, exclusions = cohort.select_binary_cohort(raw_rows, antibiotic="meropenem")
    assert [r["isolate_id"] for r in selected] == ["573.1", "573.2"]
    assert any("non_binary_phenotype:'I'" in ex["reasons"] for ex in exclusions)


def test_merge_cohort_manifest_flags_matched_unmatched_and_ambiguous():
    selected = [
        {
            "observation_id": "O1",
            "isolate_id": "573.1",
            "antibiotic": "meropenem",
            "phenotype": "S",
            "ast_method": "Broth dilution",
        },
        {
            "observation_id": "O2",
            "isolate_id": "573.2",
            "antibiotic": "meropenem",
            "phenotype": "R",
            "ast_method": "Broth dilution",
        },
        {
            "observation_id": "O3",
            "isolate_id": "573.3",
            "antibiotic": "meropenem",
            "phenotype": "R",
            "ast_method": "Broth dilution",
        },
    ]
    genomes = [
        {"genome_id": "573.1", "assembly_accession": "GCA_0001", "mlst": "ST258"},
        {"genome_id": "573.3", "assembly_accession": "GCA_0003A"},
        {"genome_id": "573.3", "assembly_accession": "GCA_0003B"},
    ]
    manifest = cohort.merge_cohort_manifest(selected, genomes)
    assert manifest[0]["match_status"] == "matched"
    assert manifest[0]["label"] == 0
    assert manifest[0]["assembly_accession"] == "GCA_0001"
    assert manifest[1]["match_status"] == "unmatched"
    assert manifest[1]["label"] == 1
    assert manifest[2]["match_status"] == "ambiguous"
