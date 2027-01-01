"""Pure-Python evaluation metrics for AMR classification and MIC regression.

Undefined metrics (for example, specificity when no negative labels exist in
the test fold) are explicitly returned as None alongside an explanation rather
than silently filled with 0.0 or fabricated values.
"""

from __future__ import annotations

import math
from typing import Any


def _safe_div(num: float, den: float) -> float | None:
    return (num / den) if den != 0 else None


def compute_auroc(y_true: list[int], y_scores: list[float]) -> float | None:
    """Compute exact AUROC using the Mann-Whitney U / rank-sum statistic.

    Handles tied scores with average ranks. Returns None if fewer than 2
    classes exist in y_true.
    """
    n_pos = sum(1 for y in y_true if y == 1)
    n_neg = sum(1 for y in y_true if y == 0)
    if n_pos == 0 or n_neg == 0 or len(y_true) != len(y_scores):
        return None

    paired = sorted(zip(y_scores, y_true), key=lambda pair: pair[0])
    rank_sum_pos = 0.0
    i = 0
    n = len(paired)
    while i < n:
        j = i
        while j + 1 < n and paired[j + 1][0] == paired[i][0]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            if paired[k][1] == 1:
                rank_sum_pos += avg_rank
        i = j + 1

    return (rank_sum_pos - (n_pos * (n_pos + 1) / 2.0)) / (n_pos * n_neg)


def compute_auprc(y_true: list[int], y_scores: list[float]) -> float | None:
    """Compute average precision (area under precision-recall curve).

    Returns None if no positive labels exist in y_true.
    """
    n_pos = sum(1 for y in y_true if y == 1)
    if n_pos == 0 or len(y_true) != len(y_scores):
        return None

    paired = sorted(zip(y_scores, y_true), key=lambda pair: pair[0], reverse=True)
    tp = 0
    ap_sum = 0.0
    for rank_idx, (_, label) in enumerate(paired, start=1):
        if label == 1:
            tp += 1
            ap_sum += tp / rank_idx
    return ap_sum / n_pos


def evaluate_binary_classification(
    y_true: list[int],
    y_pred: list[int],
    *,
    y_scores: list[float] | None = None,
) -> dict[str, Any]:
    """Compute binary resistance classification metrics (1 = R, 0 = S)."""
    if not y_true or len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must be non-empty and equal length")

    invalid = {v for v in y_true if v not in (0, 1)} | {v for v in y_pred if v not in (0, 1)}
    if invalid:
        raise ValueError(f"Binary labels must be 0 or 1, found: {sorted(invalid)}")

    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    total = len(y_true)

    sensitivity = _safe_div(tp, tp + fn)
    specificity = _safe_div(tn, tn + fp)
    precision = _safe_div(tp, tp + fp)
    f1 = (
        (2 * precision * sensitivity / (precision + sensitivity))
        if (precision is not None and sensitivity is not None and (precision + sensitivity) > 0)
        else None
    )
    balanced_accuracy = (
        ((sensitivity + specificity) / 2.0)
        if (sensitivity is not None and specificity is not None)
        else None
    )

    mcc_den = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = _safe_div((tp * tn) - (fp * fn), mcc_den)

    auroc = compute_auroc(y_true, y_scores) if y_scores is not None else None
    auprc = compute_auprc(y_true, y_scores) if y_scores is not None else None

    unavailable_reasons: dict[str, str] = {}
    if sensitivity is None:
        unavailable_reasons["sensitivity"] = "no_positive_true_labels"
    if specificity is None:
        unavailable_reasons["specificity"] = "no_negative_true_labels"
    if precision is None:
        unavailable_reasons["precision"] = "no_positive_predictions"
    if f1 is None:
        unavailable_reasons["f1"] = "precision_or_recall_undefined_or_zero"
    if balanced_accuracy is None:
        unavailable_reasons["balanced_accuracy"] = "requires_both_classes_in_y_true"
    if mcc is None:
        unavailable_reasons["mcc"] = "zero_denominator_in_confusion_matrix"
    if y_scores is not None and auroc is None:
        unavailable_reasons["auroc"] = "requires_both_classes_in_y_true"
    if y_scores is not None and auprc is None:
        unavailable_reasons["auprc"] = "no_positive_true_labels"

    return {
        "n_samples": total,
        "class_distribution": {"positive_R": tp + fn, "negative_S": tn + fp},
        "confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
        "accuracy": (tp + tn) / total,
        "precision": precision,
        "recall": sensitivity,
        "sensitivity": sensitivity,
        "specificity": specificity,
        "f1": f1,
        "balanced_accuracy": balanced_accuracy,
        "mcc": mcc,
        "auroc": auroc,
        "auprc": auprc,
        "unavailable_reasons": unavailable_reasons,
    }


def evaluate_mic_predictions(
    y_true_mic: list[float],
    y_pred_mic: list[float],
) -> dict[str, Any]:
    """Compute log2 MIC error metrics and essential agreement (±1 two-fold dilution)."""
    if not y_true_mic or len(y_true_mic) != len(y_pred_mic):
        raise ValueError("y_true_mic and y_pred_mic must be non-empty and equal length")

    log2_errors: list[float] = []
    within_one_dilution = 0
    for true_val, pred_val in zip(y_true_mic, y_pred_mic):
        if true_val <= 0 or pred_val <= 0 or not (math.isfinite(true_val) and math.isfinite(pred_val)):
            raise ValueError(f"MIC values must be finite and > 0, got ({true_val}, {pred_val})")
        err = abs(math.log2(pred_val) - math.log2(true_val))
        log2_errors.append(err)
        if err <= 1.0 + 1e-9:
            within_one_dilution += 1

    n = len(log2_errors)
    mae_log2 = sum(log2_errors) / n
    rmse_log2 = math.sqrt(sum(e * e for e in log2_errors) / n)
    return {
        "n_samples": n,
        "mae_log2_mic": mae_log2,
        "rmse_log2_mic": rmse_log2,
        "within_one_twofold_dilution": within_one_dilution / n,
    }
