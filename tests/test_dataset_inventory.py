import csv
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import retrieve_dataset_metadata as retriever  # noqa: E402


INVENTORY_DIR = REPO_ROOT / "data" / "dataset_inventory"
INVENTORY_CSV = INVENTORY_DIR / "dataset_inventory.csv"
INVENTORY_JSON = INVENTORY_DIR / "dataset_inventory.json"
INVENTORY_MD = INVENTORY_DIR / "dataset_sources.md"

VALID_STATUSES = {
    "VERIFIED",
    "PARTIALLY_VERIFIED",
    "NOT_VERIFIED",
    "UNAVAILABLE",
    "INACCESSIBLE",
}

REQUIRED_CSV_COLUMNS = [
    "dataset_name",
    "source",
    "accession",
    "organisms",
    "genome_count",
    "ast_count",
    "mic_availability",
    "antibiotics",
    "ast_method",
    "genome_linkage",
    "phenotype_labels",
    "licensing",
    "download_method",
    "quality_limitations",
    "status",
]


def test_inventory_files_exist():
    assert INVENTORY_CSV.is_file()
    assert INVENTORY_JSON.is_file()
    assert INVENTORY_MD.is_file()


def test_csv_inventory_schema_and_statuses():
    with INVENTORY_CSV.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == REQUIRED_CSV_COLUMNS
        rows = list(reader)

    assert len(rows) >= 6
    for row in rows:
        assert row["dataset_name"].strip()
        assert row["status"] in VALID_STATUSES


def test_json_inventory_scientific_policies_and_prjna415530_guardrail():
    data = json.loads(INVENTORY_JSON.read_text(encoding="utf-8"))
    assert data["schema_version"] == "1.0"
    assert data["scientific_policy"]["no_fabricated_phenotypes"] is True
    assert data["scientific_policy"]["treatment_exposure_is_not_ast_label"] is True
    assert data["scientific_policy"]["card_is_annotation_only_not_ast"] is True

    by_id = {entry["dataset_id"]: entry for entry in data["datasets"]}
    assert "nguyen_2018_kpneumoniae" in by_id
    assert by_id["nguyen_2018_kpneumoniae"]["genome_count"] == 1668
    assert by_id["nguyen_2018_kpneumoniae"]["ast_count"] == 32705

    assert by_id["card_rgi"]["phenotype_labels"] is False
    assert by_id["card_rgi"]["ast_count"] == 0

    prjna = by_id["prjna415530_pitt_2018"]
    assert prjna["suitable_for_initial_ml"] == "no_single_clone_comparative_only"
    assert prjna["mic_availability"] is True


def test_build_bvbrc_url_enforces_laboratory_evidence():
    url = retriever.build_bvbrc_url(taxon_id=573, limit=50)
    assert "eq(taxon_id,573)" in url
    assert "eq(evidence,Laboratory%20Method)" in url
    assert "limit(50)" in url


def test_build_bvbrc_url_rejects_invalid_bounds():
    with pytest.raises(ValueError):
        retriever.build_bvbrc_url(taxon_id=0, limit=50)
    with pytest.raises(ValueError):
        retriever.build_bvbrc_url(taxon_id=573, limit=50000)


def test_build_ncbi_biosample_url_includes_antibiogram_filter():
    url = retriever.build_ncbi_biosample_url("PRJNA376414", retmax=25)
    assert "PRJNA376414" in url
    assert "antibiogram" in url
    assert "retmax=25" in url


def test_fetch_to_file_dry_run_creates_no_files(tmp_path):
    target = tmp_path / "sample.json"
    result = retriever.fetch_to_file(
        url="https://example.invalid/data.json",
        output_file=target,
        source_name="bvbrc_amr",
        accession_or_filter="taxon_id=573",
        output_dir=tmp_path,
        dry_run=True,
    )
    assert result["status"] == "dry_run"
    assert not target.exists()
    assert not (tmp_path / "retrieval_log.json").exists()


def test_fetch_to_file_skips_existing_and_records_sha256(tmp_path):
    target = tmp_path / "existing.json"
    target.write_text('{"ok": true}', encoding="utf-8")

    result = retriever.fetch_to_file(
        url="https://example.invalid/data.json",
        output_file=target,
        source_name="bvbrc_amr",
        accession_or_filter="taxon_id=573",
        output_dir=tmp_path,
        overwrite=False,
    )
    assert result["status"] == "skipped_existing"
    assert result["sha256"] == retriever.calculate_sha256(target)

    log_data = json.loads((tmp_path / "retrieval_log.json").read_text(encoding="utf-8"))
    assert len(log_data) == 1
    assert log_data[0]["status"] == "skipped_existing"
