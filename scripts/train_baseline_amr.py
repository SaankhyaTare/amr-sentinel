"""Train and evaluate a leakage-aware baseline AMR classifier using grouped CV.

Uses pure NumPy L2-regularized Logistic Regression on AMRFinderPlus binary
features (`amr_features`). Reports **out-of-fold** metrics only — never treats
training accuracy as performance.

Scientific safeguards:
- Splits strictly by group (`bioproject_accession` by default, or `mlst` /
  `isolate_id`) using `grouped_kfold_splits()` + `assert_no_group_leakage()`.
- Fits feature vocabulary strictly inside each training fold (zero leakage).
- Computes Accuracy, Precision, Recall, Specificity, F1, Balanced Accuracy,
  MCC, AUROC, AUPRC, and Confusion Matrix on pooled out-of-fold predictions.
- Clearly marks results as uncalibrated research-prototype outputs.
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
    grouped_kfold_splits,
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
        description="Run grouped k-fold CV Logistic Regression on paired AMR features."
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
        help="Grouping column for leakage-free CV (default: bioproject_accession).",
    )
    parser.add_argument(
        "--folds",
        type=int,
        default=5,
        help="Number of grouped CV folds (default: 5).",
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
    if len(records) < args.folds:
        print(
            f"Need at least {args.folds} paired records for {args.folds}-fold CV, found {len(records)}",
            file=sys.stderr,
        )
        return 1

    # Explicit fallback marker for missing group identifiers.
    missing_group_count = 0
    for r in records:
        if not str(r.get(args.group_key) or "").strip():
            missing_group_count += 1
            r[args.group_key] = f"missing_group::{r['isolate_id']}"

    distinct_groups = sorted({str(r[args.group_key]).strip() for r in records})
    effective_folds = min(args.folds, len(distinct_groups))
    if effective_folds < 2:
        print(
            f"Insufficient distinct {args.group_key!r} groups ({len(distinct_groups)}) for grouped CV.",
            file=sys.stderr,
        )
        return 1

    folds = grouped_kfold_splits(
        records,
        group_key=args.group_key,
        n_splits=effective_folds,
        seed=args.seed,
    )

    oof_true: list[int] = []
    oof_pred: list[int] = []
    oof_scores: list[float] = []
    fold_summaries: list[dict[str, Any]] = []

    for fold_idx, (train_recs, val_recs) in enumerate(folds, start=1):
        assert_no_group_leakage(train_recs, val_recs, group_key=args.group_key)
        train_vocab = sorted(
            {feat for r in train_recs for feat in (r.get("amr_features") or {}).keys()}
        )
        X_train, y_train = vectorize_records(train_recs, train_vocab)
        X_val, y_val = vectorize_records(val_recs, train_vocab)

        weights, bias = fit_logistic_regression_l2(
            X_train,
            y_train.astype(np.float64),
            l2_strength=args.l2,
        )
        val_scores = _sigmoid(X_val @ weights + bias).tolist()
        val_preds = [1 if s >= 0.5 else 0 for s in val_scores]

        fold_metrics = evaluate_binary_classification(
            y_val.tolist(), val_preds, y_scores=val_scores
        )
        fold_summaries.append(
            {
                "fold": fold_idx,
                "train_records": len(train_recs),
                "val_records": len(val_recs),
                "train_feature_count": len(train_vocab),
                "val_class_distribution": fold_metrics["class_distribution"],
                "val_accuracy": fold_metrics["accuracy"],
                "val_auroc": fold_metrics["auroc"],
                "val_auprc": fold_metrics["auprc"],
            }
        )

        oof_true.extend(y_val.tolist())
        oof_pred.extend(val_preds)
        oof_scores.extend(val_scores)

    oof_metrics = evaluate_binary_classification(
        oof_true, oof_pred, y_scores=oof_scores
    )

    # Fit once on full cohort ONLY to inspect descriptive feature weights (never used for metrics).
    full_vocab = sorted(
        {feat for r in records for feat in (r.get("amr_features") or {}).keys()}
    )
    X_full, y_full = vectorize_records(records, full_vocab)
    full_w, _ = fit_logistic_regression_l2(
        X_full, y_full.astype(np.float64), l2_strength=args.l2
    )
    ranked_weights = sorted(
        zip(full_vocab, full_w.tolist()), key=lambda kv: kv[1], reverse=True
    )

    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": "L2-regularized Logistic Regression (NumPy baseline)",
        "validation_strategy": f"{effective_folds}-fold grouped CV on {args.group_key}",
        "calibrated": False,
        "clinical_validation": False,
        "source_features_json": str(args.features_json),
        "cohort_summary": {
            "total_observations": len(records),
            "unique_isolates": len({r["isolate_id"] for r in records}),
            "distinct_groups": len(distinct_groups),
            "missing_group_fallbacks": missing_group_count,
            "resistant_observations": sum(1 for r in records if int(r["label"]) == 1),
            "susceptible_observations": sum(1 for r in records if int(r["label"]) == 0),
        },
        "hyperparameters": {"l2_strength": args.l2, "lr": 0.2, "steps": 800, "threshold": 0.5, "seed": args.seed},
        "out_of_fold_metrics": oof_metrics,
        "folds": fold_summaries,
        "descriptive_top_resistant_features": [
            {"feature": name, "weight": round(w, 4)} for name, w in ranked_weights[:10] if w > 0
        ],
        "descriptive_top_susceptible_features": [
            {"feature": name, "weight": round(w, 4)} for name, w in ranked_weights[-10:][::-1] if w < 0
        ],
        "limitations": [
            "Exploratory research prototype; not clinically validated.",
            "Raw logistic scores are uncalibrated probabilities.",
            "Small or imbalanced cohorts can still be confounded by clonal background and co-selection.",
        ],
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "baseline_cv_evaluation.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# PREDICT Grouped Cross-Validation Report",
        "",
        f"- **Model:** {result['model']}",
        f"- **Validation:** `{result['validation_strategy']}` (`seed={args.seed}`)",
        f"- **Cohort:** {result['cohort_summary']['total_observations']} observations "
        f"(R={result['cohort_summary']['resistant_observations']}, "
        f"S={result['cohort_summary']['susceptible_observations']}, "
        f"groups={result['cohort_summary']['distinct_groups']})",
        "- **Calibrated:** No | **Clinical validation:** No",
        "",
        "## Pooled Out-of-Fold Metrics (Zero Group Leakage)",
        "",
        f"- **Accuracy:** {oof_metrics['accuracy']:.3f}",
        f"- **Precision:** {oof_metrics['precision']}",
        f"- **Recall / Sensitivity:** {oof_metrics['sensitivity']}",
        f"- **Specificity:** {oof_metrics['specificity']}",
        f"- **F1:** {oof_metrics['f1']}",
        f"- **Balanced accuracy:** {oof_metrics['balanced_accuracy']}",
        f"- **MCC:** {oof_metrics['mcc']}",
        f"- **AUROC:** {oof_metrics['auroc']}",
        f"- **AUPRC:** {oof_metrics['auprc']}",
        f"- **Confusion matrix:** `{oof_metrics['confusion_matrix']}`",
        "",
        "## Limitations",
        "",
        *[f"- {item}" for item in result["limitations"]],
    ]
    (args.output_dir / "baseline_cv_evaluation.md").write_text(
        "\n".join(md_lines) + "\n", encoding="utf-8"
    )

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
