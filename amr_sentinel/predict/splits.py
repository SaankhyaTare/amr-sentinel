"""Leakage-resistant grouped splitting for bacterial genomic AST datasets.

Randomly splitting individual isolate-antibiotic observations causes severe
data leakage when multiple observations share the same isolate, replicate
group, clonal lineage, or study batch. These utilities split strictly by group
identifier so no group ever crosses between train and test partitions.
"""

from __future__ import annotations

import hashlib
from typing import Any


def _stable_group_rank(group_id: str, seed: int) -> str:
    """Return a deterministic SHA-256 hex digest for reproducible group ordering."""
    payload = f"{seed}:{group_id}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def grouped_train_test_split(
    records: list[dict[str, Any]],
    *,
    group_key: str = "isolate_id",
    test_fraction: float = 0.2,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Split records into train and test lists with zero shared group values.

    Args:
        records: List of observation dicts.
        group_key: Field identifying the leakage boundary (e.g., `isolate_id`,
            `replicate_group`, `lineage`, or `study_id`).
        test_fraction: Target fraction of distinct groups to place in test (0 < f < 1).
        seed: Integer seed controlling deterministic group ordering.

    Returns:
        (train_records, test_records, split_report)

    Raises:
        ValueError: If fewer than 2 distinct groups exist, test_fraction is invalid,
            or any record is missing a non-empty group_key value.
    """
    if not (0.0 < test_fraction < 1.0):
        raise ValueError(f"test_fraction must be between 0 and 1, got {test_fraction}")
    if not records:
        raise ValueError("records must not be empty")

    groups: dict[str, list[dict[str, Any]]] = {}
    for index, record in enumerate(records):
        raw_group = record.get(group_key)
        group_id = str(raw_group).strip() if raw_group is not None else ""
        if not group_id:
            raise ValueError(
                f"Record at index {index} is missing non-empty group_key={group_key!r}"
            )
        groups.setdefault(group_id, []).append(record)

    if len(groups) < 2:
        raise ValueError(
            f"Need at least 2 distinct {group_key!r} groups to split, got {len(groups)}"
        )

    ordered_groups = sorted(
        groups.keys(),
        key=lambda gid: _stable_group_rank(gid, seed),
    )
    n_test_groups = max(1, min(len(ordered_groups) - 1, round(len(ordered_groups) * test_fraction)))
    test_group_ids = set(ordered_groups[:n_test_groups])
    train_group_ids = set(ordered_groups[n_test_groups:])

    train_records = [
        rec for gid in ordered_groups[n_test_groups:] for rec in groups[gid]
    ]
    test_records = [
        rec for gid in ordered_groups[:n_test_groups] for rec in groups[gid]
    ]

    report = {
        "group_key": group_key,
        "seed": seed,
        "test_fraction_requested": test_fraction,
        "total_groups": len(ordered_groups),
        "train_groups": len(train_group_ids),
        "test_groups": len(test_group_ids),
        "train_records": len(train_records),
        "test_records": len(test_records),
        "group_overlap": len(train_group_ids & test_group_ids),
    }
    return train_records, test_records, report


def assert_no_group_leakage(
    train_records: list[dict[str, Any]],
    test_records: list[dict[str, Any]],
    *,
    group_key: str = "isolate_id",
) -> None:
    """Raise ValueError if any non-empty group_key value appears in both splits."""
    train_groups = {
        str(r.get(group_key)).strip()
        for r in train_records
        if r.get(group_key) is not None and str(r.get(group_key)).strip()
    }
    test_groups = {
        str(r.get(group_key)).strip()
        for r in test_records
        if r.get(group_key) is not None and str(r.get(group_key)).strip()
    }
    overlap = sorted(train_groups & test_groups)
    if overlap:
        raise ValueError(
            f"Data leakage detected on {group_key!r}: {len(overlap)} shared groups "
            f"(first: {overlap[0]!r})"
        )
