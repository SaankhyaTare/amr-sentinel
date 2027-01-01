"""PREDICT dataset, feature extraction, splitting, evaluation, registry, and inference."""

from amr_sentinel.predict.schemas import (
    ALLOWED_MIC_OPERATORS,
    ALLOWED_PHENOTYPES,
    REQUIRED_OBSERVATION_FIELDS,
    SCHEMA_VERSION,
    parse_censored_mic,
)
from amr_sentinel.predict.validation import (
    validate_observation,
    validate_observations,
)
from amr_sentinel.predict.matching import match_ast_to_genomes
from amr_sentinel.predict.dataset import (
    build_normalized_dataset,
    normalize_bvbrc_amr_record,
)
from amr_sentinel.predict.features import (
    FEATURE_SCHEMA_VERSION,
    extract_features_from_report,
)
from amr_sentinel.predict.splits import (
    assert_no_group_leakage,
    grouped_kfold_splits,
    grouped_train_test_split,
)
from amr_sentinel.predict.evaluation import (
    compute_auprc,
    compute_auroc,
    evaluate_binary_classification,
    evaluate_mic_predictions,
)
from amr_sentinel.predict.registry import (
    MODEL_REGISTRY_VERSION,
    find_compatible_model,
    load_registry_index,
    validate_model_metadata,
)
from amr_sentinel.predict.inference import (
    PREDICTION_STATUSES,
    build_unavailable_prediction,
    predict_susceptibility,
)

__all__ = [
    "ALLOWED_MIC_OPERATORS",
    "ALLOWED_PHENOTYPES",
    "FEATURE_SCHEMA_VERSION",
    "MODEL_REGISTRY_VERSION",
    "PREDICTION_STATUSES",
    "REQUIRED_OBSERVATION_FIELDS",
    "SCHEMA_VERSION",
    "assert_no_group_leakage",
    "build_normalized_dataset",
    "build_unavailable_prediction",
    "compute_auprc",
    "compute_auroc",
    "evaluate_binary_classification",
    "evaluate_mic_predictions",
    "extract_features_from_report",
    "find_compatible_model",
    "grouped_kfold_splits",
    "grouped_train_test_split",
    "load_registry_index",
    "match_ast_to_genomes",
    "normalize_bvbrc_amr_record",
    "parse_censored_mic",
    "predict_susceptibility",
    "validate_model_metadata",
    "validate_observation",
    "validate_observations",
]
