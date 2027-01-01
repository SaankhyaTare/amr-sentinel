import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import retrieve_dataset_metadata as retriever  # noqa: E402
from amr_sentinel.predict import (  # noqa: E402
    assert_no_group_leakage,
    compute_auprc,
    compute_auroc,
    evaluate_binary_classification,
    grouped_kfold_splits,
    validate_observations,
)


def _obs(**overrides):
    base = {
        "observation_id": "OBS1",
        "isolate_id": "ISO_1",
        "genome_accession": "573.1",
        "organism": "Klebsiella pneumoniae",
        "antibiotic": "meropenem",
        "mic_operator": "=",
        "mic_value": 1.0,
        "mic_unit": "mg/L",
        "ast_method": "Broth dilution",
        "phenotype": "S",
        "source": "test",
    }
    base.update(overrides)
    return base


def test_different_mics_same_method_are_conflicts_not_duplicates():
    records = [
        _obs(observation_id="O1", mic_value=0.5, phenotype="S"),
        _obs(observation_id="O2", mic_value=16.0, phenotype="R"),
    ]
    valid, exclusions = validate_observations(records)
    assert valid == []
    assert len(exclusions) == 2
    for ex in exclusions:
        assert "conflicting_ast_measurement" in ex["reasons"]
        assert "conflicting_mic_measurement" in ex["reasons"]
        assert "conflicting_ast_phenotype" in ex["reasons"]
        assert "duplicate_observation" not in ex["reasons"]


def test_identical_repeated_measurement_is_deduplicated():
    records = [
        _obs(observation_id="O1", mic_value=2.0, phenotype="S"),
        _obs(observation_id="O2", mic_value=2.0, phenotype="S"),
    ]
    valid, exclusions = validate_observations(records)
    assert len(valid) == 1
    assert len(exclusions) == 1
    assert exclusions[0]["reasons"] == ["duplicate_observation"]


def test_grouped_kfold_splits_has_zero_overlap():
    records = [
        {"bioproject_accession": f"PRJ_{i}", "isolate_id": f"ISO_{i}_{j}"}
        for i in range(6)
        for j in range(2)
    ]
    folds = grouped_kfold_splits(records, group_key="bioproject_accession", n_splits=3, seed=42)
    assert len(folds) == 3
    for train_recs, val_recs in folds:
        assert_no_group_leakage(train_recs, val_recs, group_key="bioproject_accession")


def test_auroc_and_auprc_exact_and_single_class():
    assert compute_auroc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert compute_auroc([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1]) == 0.0
    assert compute_auroc([1, 1], [0.8, 0.9]) is None

    assert compute_auprc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert compute_auprc([0, 0], [0.1, 0.2]) is None

    ev = evaluate_binary_classification([0, 1], [0, 1], y_scores=[0.2, 0.9])
    assert ev["auroc"] == 1.0
    assert ev["auprc"] == 1.0


def test_retrieve_bvbrc_url_supports_antibiotic_filter():
    url = retriever.build_bvbrc_url(573, 500, antibiotic="meropenem")
    assert "eq(taxon_id,573)" in url
    assert "eq(antibiotic,meropenem)" in url
    assert "eq(evidence,Laboratory%20Method)" in url
