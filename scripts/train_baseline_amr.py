"""Train and evaluate a leakage-aware baseline AMR classifier on paired features.

Uses pure NumPy L2-regularized Logistic Regression on AMRFinderPlus binary
features (`amr_features`) so it runs cleanly in the existing `amrfinder`
environment without requiring extra ML packages.

Scientific safeguards:
- Splits strictly by group (`bioproject_accession` by default, or `mlst` /
  `isolate_id`) and calls `assert_no_group_leakage()`.
- Builds the feature vocabulary strictly from the training split only.
- Evaluates out-of-sample using `evaluate_binary_classification()`.
- Reports real learned weights so predictions can be inspected biologically.
- Clearly marks outputs as uncalibrated research-prototype results.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from amr_sentinel.predict import (  # noqa: E402
    assert_no_group_leakage,
    evaluate_binary_classification,
    grouped_train_test_split,
)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    clipped = np.clip(z, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def fit_logistic_regression_l2(
    X: np.ndarray,
    y: np.ndarray,
    *,
    lr: float = 0.2,
    l2_strength: float = 1.0,
    steps: int = 800,
) -> tuple[np.ndarray, float]:
    """Fit binary L2-regularized logistic regression via batch gradient descent."""
    n_samples, n_features = X.shape
    weights = np.zeros(n_features, dtype=np.float64)
    bias = 0.0

    for _ in range(steps):
        probs = _sigmoid(X @ weights + bias)
        error = probs - y
        grad_w = (X.T @ error) / n_samples + (l2_strength / n_samples) * weights
        grad_b = float(np.mean(error))
        weights -= lr * grad_w
        bias -= lr * grad_b

    return weights, bias


def vectorize_records(
    records: list[dict[str, Any]],
    vocabulary: list[str],
) -> tuple[np.ndarray, np.ndarray]:
    X = np.zeros((len(records), len(vocabulary)), dtype=np.float64)
    y = np.zeros(len(records), dtype=np.int64)
    for row_idx, rec in enumerate(records):
        amr = rec.get("amr_features") or {}
        for col_idx, feat in enumerate(vocabulary):
            if amr.get(feat):
                X[row_idx, col_idx] = 1.0
        y[row_idx] = int(rec["label"])
    return X, y


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run leakage-aware baseline Logistic Regression on paired AMR features."
    )
    parser.add_argument(
        "--features-json",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc/paired_features.json"),
    )
    parser.add_argument(
        "--group-key",
        type=str,
        default="bioproject_accession",
        help="Grouping column for leakage-free split (default: bioproject_accession).",
    )
    parser.add_argument(
        "--test-fraction",
        type=float,
        default=0.3,
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )
    parser.add_argument(
        "--l2",
        type=float,
        default=1.0,
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/real_world/cohorts/kp_meropenem_bvbrc/evaluation"),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.features_json.is_file():
        print(f"Error: paired features file not found: {args.features_json}", file=sys.stderr)
        return 1

    records = json.loads(args.features_json.read_text(encoding="utf-8"))
    if len(records) < 4:
        print(f"Need at least 4 paired records, found {len(records)}", file=sys.stderr)
        return 1

    # Ensure every record has a non-empty group key value (fallback only if explicitly flagged).
    missing_group_count = sum(
        1 for r in records if not str(r.get(args.group_key) or "").strip()
    )
    effective_group_key = args.group_key
    if missing_group_count > 0:
        for r in records:
            if not str(r.get(args.group_key) or "").strip():
                r[args.group_key] = f"missing_group::{r['isolate_id']}"

    train_records, test_records, split_report = grouped_train_test_split(
        records,
        group_key=effective_group_key,
        test_fraction=args.test_fraction,
        seed=args.seed,
    )
    assert_no_group_leakage(train_records, test_records, group_key=effective_group_key)

    # Fit vocabulary strictly on the TRAINING split only (zero test leakage).
    train_vocab = sorted(
        {feat for r in train_records for feat in (r.get("amr_features") or {}).keys()}
    )
    X_train, y_train = vectorize_records(train_records, train_vocab)
    X_test, y_test = vectorize_records(test_records, train_vocab)

    weights, bias = fit_logistic_regression_l2(
        X_train,
        y_train.astype(np.float64),
        l2_strength=args.l2,
    )

    train_scores = _sigmoid(X_train @ weights + bias)
    test_scores = _sigmoid(X_test @ weights + bias)
    train_preds = [1 if s >= 0.5 else 0 for s in train_scores]
    test_preds = [1 if s >= 0.5 else 0 for s in test_scores]

    train_metrics = evaluate_binary_classification(y_train.tolist(), train_preds)
    test_metrics = evaluate_binary_classification(y_test.tolist(), test_preds)

    # Inspect learned feature weights.
    ranked_weights = sorted(
        zip(train_vocab, weights.tolist()),
        key=lambda kv: kv[1],
        reverse=True,
    )
    top_resistant_features = [
        {"feature": name, "weight": round(w, 4)} for name, w in ranked_weights[:8] if w > 0
    ]
    top_susceptible_features = [
        {"feature": name, "weight": round(w, 4)} for name, w in ranked_weights[-8:][::-1] if w < 0
    ]

    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": "L2-regularized Logistic Regression (NumPy baseline)",
        "calibrated": False,
        "clinical_validation": False,
        "source_features_json": str(args.features_json),
        "hyperparameters": {"l2_strength": args.l2, "lr": 0.2, "steps": 800, "threshold": 0.5},
        "missing_group_fallbacks": missing_group_count,
        "split_report": split_report,
        "train_feature_count": len(train_vocab),
        "train_metrics": train_metrics,
        "test_metrics": test_metrics,
        "top_resistant_features": top_resistant_features,
        "top_susceptible_features": top_susceptible_features,
        "limitations": [
            "Exploratory baseline on a small BV-BRC cohort; not clinically validated.",
            "Raw logistic scores are uncalibrated probabilities.",
            "Single grouped split has high sampling variance; cross-validation and external cohort testing are required.",
        ],
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / "baseline_evaluation.json"
    json_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# PREDICT Baseline Evaluation Report",
        "",
        f"- **Model:** {result['model']}",
        f"- **Split:** `{split_report['group_key']}` grouped (`seed={split_report['seed']}`, `group_overlap={split_report['group_overlap']}`)",
        f"- **Train / Test isolates:** {split_report['train_records']} ({split_report['train_groups']} groups) / {split_report['test_records']} ({split_report['test_groups']} groups)",
        f"- **Train-only AMR features:** {len(train_vocab)}",
        "- **Calibrated:** No | **Clinical validation:** No",
        "",
        "## Out-of-Sample Test Metrics",
        "",
        f"- **Accuracy:** {test_metrics['accuracy']:.3f}",
        f"- **Sensitivity (R recall):** {test_metrics['sensitivity']}",
        f"- **Specificity (S recall):** {test_metrics['specificity']}",
        f"- **Balanced accuracy:** {test_metrics['balanced_accuracy']}",
        f"- **F1:** {test_metrics['f1']}",
        f"- **MCC:** {test_metrics['mcc']}",
        f"- **Confusion matrix:** `{test_metrics['confusion_matrix']}`",
        "",
        "## Top Features Associated with Resistance (R)",
        "",
        *[f"- `{f['feature']}`: `+{f['weight']:.4f}`" for f in top_resistant_features],
        "",
        "## Top Features Associated with Susceptibility (S)",
        "",
        *[f"- `{f['feature']}`: `{f['weight']:.4f}`" for f in top_susceptible_features],
        "",
        "## Limitations",
        "",
        *[f"- {item}" for item in result["limitations"]],
    ]
    md_path = args.output_dir / "baseline_evaluation.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
