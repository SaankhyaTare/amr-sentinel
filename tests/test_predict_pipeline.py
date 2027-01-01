import pytest

from amr_sentinel.predict import (
    FEATURE_SCHEMA_VERSION,
    assert_no_group_leakage,
    evaluate_binary_classification,
    evaluate_mic_predictions,
    find_compatible_model,
    grouped_train_test_split,
    predict_susceptibility,
    validate_model_metadata,
)


def _sample_model_meta(**overrides):
    meta = {
        "model_id": "kp_mem_baseline_v1",
        "organism": "Klebsiella pneumoniae",
        "antibiotic": "meropenem",
        "target": "resistance_classification",
        "model_version": "1.0.0",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "dataset_version": "1.0",
        "training_date": "2027-01-01",
        "validation_strategy": "grouped_isolate_split",
        "calibrated": False,
        "clinical_validation": False,
    }
    meta.update(overrides)
    return meta


def test_grouped_train_test_split_is_deterministic_and_leak_free():
    records = [
        {"isolate_id": f"ISO_{i}", "antibiotic": abx}
        for i in range(10)
        for abx in ("meropenem", "ciprofloxacin")
    ]
    tr1, te1, rep1 = grouped_train_test_split(records, group_key="isolate_id", test_fraction=0.3, seed=7)
    tr2, te2, _ = grouped_train_test_split(records, group_key="isolate_id", test_fraction=0.3, seed=7)

    assert tr1 == tr2
    assert te1 == te2
    assert rep1["group_overlap"] == 0
    assert_no_group_leakage(tr1, te1, group_key="isolate_id")


def test_assert_no_group_leakage_raises_on_overlap():
    train = [{"isolate_id": "ISO_1"}]
    test = [{"isolate_id": "ISO_1"}]
    with pytest.raises(ValueError, match="Data leakage detected"):
        assert_no_group_leakage(train, test, group_key="isolate_id")


def test_evaluate_binary_classification_and_missing_class():
    res = evaluate_binary_classification([1, 1, 0, 0], [1, 0, 0, 0])
    assert res["confusion_matrix"] == {"tp": 1, "tn": 2, "fp": 0, "fn": 1}
    assert res["sensitivity"] == 0.5
    assert res["specificity"] == 1.0
    assert res["accuracy"] == 0.75

    single_class = evaluate_binary_classification([1, 1], [1, 1])
    assert single_class["specificity"] is None
    assert "specificity" in single_class["unavailable_reasons"]


def test_evaluate_mic_predictions_twofold_dilution():
    res = evaluate_mic_predictions([1.0, 4.0, 8.0], [2.0, 4.0, 32.0])
    assert res["n_samples"] == 3
    assert pytest.approx(res["within_one_twofold_dilution"], 1e-6) == 2 / 3
    assert pytest.approx(res["mae_log2_mic"], 1e-6) == 1.0


def test_model_registry_metadata_and_compatibility():
    meta = _sample_model_meta()
    assert validate_model_metadata(meta) == []

    assert find_compatible_model([], organism="Klebsiella pneumoniae", antibiotic="meropenem", feature_schema_version="1.0") == (None, "MODEL_NOT_AVAILABLE")
    assert find_compatible_model([meta], organism="Escherichia coli", antibiotic="meropenem", feature_schema_version="1.0") == (None, "UNSUPPORTED_ORGANISM")
    assert find_compatible_model([meta], organism="Klebsiella pneumoniae", antibiotic="colistin", feature_schema_version="1.0") == (None, "UNSUPPORTED_ANTIBIOTIC")
    assert find_compatible_model([meta], organism="Klebsiella pneumoniae", antibiotic="meropenem", feature_schema_version="9.9") == (None, "FEATURE_SCHEMA_MISMATCH")

    found, status = find_compatible_model([meta], organism="Klebsiella pneumoniae", antibiotic="meropenem", feature_schema_version="1.0")
    assert status == "MODEL_FOUND"
    assert found["model_id"] == "kp_mem_baseline_v1"


def test_predict_susceptibility_never_fabricates_predictions():
    features = {
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "organism": "Klebsiella pneumoniae",
        "amr_features": {"amr_gene::blaKPC-2": 1},
    }
    res_empty = predict_susceptibility(features, antibiotic="meropenem", registry_entries=[])
    assert res_empty["status"] == "MODEL_NOT_AVAILABLE"
    assert res_empty["predicted_category"] is None
    assert res_empty["predicted_mic"] is None

    res_unvalidated = predict_susceptibility(features, antibiotic="meropenem", registry_entries=[_sample_model_meta()])
    assert res_unvalidated["status"] == "MODEL_NOT_VALIDATED"
    assert res_unvalidated["predicted_category"] is None
