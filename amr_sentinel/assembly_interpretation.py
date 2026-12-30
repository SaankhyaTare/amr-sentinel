"""Interpret aggregate assembly statistics without assessing biological findings.

Thresholds are optional, study-specific review triggers. No default threshold
is assumed. N50 is reported as context and has no automatic pass/fail cutoff.
"""

from collections.abc import Mapping
import math


_METRICS = {
    "contig_count": ("# contigs", "# contigs (>= 0 bp)"),
    "ns_per_100kbp": ("# N's per 100 kbp", "N's per 100 kbp"),
    "n50": ("N50",),
}

_RATIONALES = {
    "contig_count": (
        "More contigs can indicate fragmentation. Assembly boundaries can "
        "limit interpretation of sequence context."
    ),
    "ns_per_100kbp": (
        "Ambiguous bases can leave parts of an assembly unresolved."
    ),
}

_LIMITATION = (
    "Aggregate statistics do not establish assembly correctness, completeness "
    "or the validity of individual findings. Thresholds depend on the study."
)


def _number(value, metric):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("expected a number")
    try:
        number = float(value)
    except (ValueError, OverflowError) as error:
        raise ValueError("expected a number") from error
    if not math.isfinite(number) or number < 0:
        raise ValueError("expected a finite nonnegative number")
    if metric in ("contig_count", "n50") and not number.is_integer():
        raise ValueError("expected a whole number")
    if metric == "ns_per_100kbp" and number > 100000:
        raise ValueError("value exceeds 100000 per 100 kbp")
    return int(number) if metric in ("contig_count", "n50") else number


def interpret_assembly_quality(quast_result, *, thresholds=None):
    """Summarize QUAST metrics and flag values above configured thresholds.

    Supported thresholds are contig_count and ns_per_100kbp. A missing or
    non-completed QUAST result is unavailable. Invalid configuration raises
    ValueError. Missing or invalid metrics are recorded in metric_issues.
    """
    if thresholds is None:
        thresholds = {}
    if not isinstance(thresholds, Mapping):
        raise ValueError("thresholds must be a mapping")
    configured = {}
    for metric, value in thresholds.items():
        if metric not in _RATIONALES:
            raise ValueError(f"Unsupported threshold: {metric}")
        configured[metric] = _number(value, metric)

    result = {
        "status": "unavailable",
        "metrics": {},
        "thresholds": configured,
        "warnings": [],
        "metric_issues": {},
        "limitations": [_LIMITATION],
    }
    if not isinstance(quast_result, Mapping):
        result["metric_issues"]["quast"] = "QUAST result is missing or malformed."
        return result
    if quast_result.get("status") != "completed":
        result["metric_issues"]["quast"] = "QUAST did not complete."
        return result
    raw = quast_result.get("metrics")
    if not isinstance(raw, Mapping):
        result["metric_issues"]["quast"] = "QUAST metrics are missing or malformed."
        return result

    for metric, names in _METRICS.items():
        key = next((name for name in names if name in raw), None)
        if key is None:
            result["metric_issues"][metric] = "Metric is missing."
            continue
        try:
            value = _number(raw[key], metric)
        except ValueError as error:
            result["metric_issues"][metric] = str(error)
            continue
        result["metrics"][metric] = value
        if metric in configured and value > configured[metric]:
            result["warnings"].append({
                "metric": metric,
                "observed": value,
                "threshold": configured[metric],
                "severity": "review",
                "rationale": _RATIONALES[metric],
            })

    if result["metrics"]:
        result["status"] = "partial" if result["metric_issues"] else "completed"
    return result
