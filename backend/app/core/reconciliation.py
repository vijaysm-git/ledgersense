"""Exact reconciliation of parsed ledger snapshots to printed Tally totals."""

from __future__ import annotations

from decimal import Decimal
from typing import Mapping

from .engine import BUCKETS, Ledger


TALLY_GROUP_BUCKETS = (
    "pending_bills",
    "under_29",
    "days_29_60",
    "days_60_90",
    "over_90",
    "on_account",
)


def reconcile_snapshot(
    *,
    company: str,
    as_of: str,
    report_total: Decimal,
    tally_buckets: Mapping[str, Decimal],
    snapshot_company: str,
    snapshot_as_of: str,
    ledgers: list[Ledger],
) -> dict:
    if not company.strip() or company.strip() != snapshot_company.strip():
        raise ValueError("Printed report and snapshot company identities must match.")
    if not as_of or as_of != snapshot_as_of:
        raise ValueError("Printed report and snapshot dates must match.")
    if set(tally_buckets) != set(TALLY_GROUP_BUCKETS):
        raise ValueError("Printed report must declare every supported Tally Group Outstandings bucket.")
    if not report_total.is_finite() or any(not value.is_finite() for value in tally_buckets.values()):
        raise ValueError("Reconciliation values must be finite decimal amounts.")
    if any(not ledger.ageing_available for ledger in ledgers):
        raise ValueError("Reconciliation requires snapshot ledgers with ageing buckets.")
    if any(
        not amount.is_finite()
        for ledger in ledgers
        for amount in (ledger.total, *ledger.bucket_values().values())
    ):
        raise ValueError("Snapshot values must be finite decimal amounts.")

    actual_total = sum((ledger.total for ledger in ledgers), Decimal("0"))
    actual_buckets = {
        bucket: sum((ledger.bucket_values()[bucket] for ledger in ledgers), Decimal("0"))
        for bucket in BUCKETS
    }
    expected_buckets = {
        "current": tally_buckets["under_29"] + tally_buckets["on_account"],
        "1_30": Decimal("0"),
        "31_60": tally_buckets["days_29_60"],
        "61_90": tally_buckets["days_60_90"],
        "over_90": tally_buckets["over_90"],
    }
    metrics: dict[str, dict[str, str]] = {}
    comparisons = [
        ("report_total", report_total, actual_total),
        ("pending_bills_check", report_total, tally_buckets["pending_bills"]),
        *[
            (bucket, expected_buckets[bucket], actual_buckets[bucket])
            for bucket in expected_buckets
        ],
    ]
    for name, expected, actual in comparisons:
        metrics[name] = {
            "expected": str(expected),
            "actual": str(actual),
            "difference": str(actual - expected),
        }

    differences = [
        {"metric": name, **values}
        for name, values in metrics.items()
        if Decimal(values["difference"]) != 0
    ]
    return {
        "company": company.strip(),
        "as_of": as_of,
        "matches": not differences,
        "metrics": metrics,
        "differences": differences,
        "bucket_mapping": {
            "current": "under_29 + on_account",
            "1_30": "not provided by this Tally mapping; treated as zero",
            "31_60": "days_29_60",
            "61_90": "days_60_90",
            "over_90": "over_90",
        },
    }
