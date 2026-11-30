#!/usr/bin/env python3
"""Reconcile a private printed Tally report to a checksummed snapshot package."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from app.core import (
    Ledger,
    SnapshotPart,
    reconcile_snapshot,
    verify_snapshot_parts,
)
from app.core.reconciliation import TALLY_GROUP_BUCKETS


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError("Could not read the private printed-report YAML.") from exc
    if not isinstance(value, dict):
        raise ValueError("Printed-report YAML must contain a mapping.")
    return value


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Could not read the snapshot manifest JSON.") from exc
    if not isinstance(value, dict):
        raise ValueError("Snapshot manifest must contain a JSON object.")
    return value


def _company(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Company identity must be a non-empty string.")
    return value.strip()


def _iso_date(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError as exc:
            raise ValueError("Report and snapshot dates must use YYYY-MM-DD.") from exc
    raise ValueError("Report and snapshot dates must use YYYY-MM-DD.")


def _decimal(value: Any) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("Amounts must be exact YAML integers or quoted decimal strings.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Report amounts must be decimal values.") from exc
    if not amount.is_finite():
        raise ValueError("Report amounts must be finite decimal values.")
    return amount


def _load_snapshot_parts(manifest: dict[str, Any], parts_dir: Path) -> list[Ledger]:
    declarations = manifest.get("parts")
    if not isinstance(declarations, list) or not declarations:
        raise ValueError("Snapshot manifest must declare every snapshot part.")

    parts: list[SnapshotPart] = []
    for declaration in declarations:
        if not isinstance(declaration, dict):
            raise ValueError("Snapshot part declarations must be mappings.")
        name, checksum = declaration.get("file"), declaration.get("sha256")
        if not isinstance(name, str) or not isinstance(checksum, str):
            raise ValueError("Each snapshot part must declare a file and SHA-256 checksum.")
        parts.append(SnapshotPart(name, checksum))

    verified = verify_snapshot_parts(parts_dir, parts)
    ledgers: list[Ledger] = []
    try:
        for content in verified.values():
            rows = json.loads(content)
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise ValueError
            for row in rows:
                buckets = row.get("buckets")
                if (
                    not isinstance(row.get("total"), str)
                    or not isinstance(buckets, dict)
                    or any(not isinstance(value, str) for value in buckets.values())
                ):
                    raise ValueError
                ledgers.append(Ledger.from_json(row))
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError, InvalidOperation) as exc:
        raise ValueError("A checksummed snapshot part does not contain valid ledger rows.") from exc
    return ledgers


def reconcile_files(manifest_path: Path, report_path: Path, parts_dir: Path | None = None) -> dict:
    """Load private inputs, verify completeness, and return exact comparison results."""
    manifest = _read_json(manifest_path)
    report = _read_yaml(report_path)
    snapshot_company = _company(manifest.get("company"))
    snapshot_as_of = _iso_date(manifest.get("as_of"))
    report_company = _company(report.get("company"))
    report_as_of = _iso_date(report.get("as_of"))

    report_buckets = report.get("buckets")
    if not isinstance(report_buckets, dict) or set(report_buckets) != set(TALLY_GROUP_BUCKETS):
        raise ValueError("Printed report must include every supported Tally Group Outstandings bucket.")
    tally_buckets = {name: _decimal(report_buckets[name]) for name in TALLY_GROUP_BUCKETS}
    return reconcile_snapshot(
        company=report_company,
        as_of=report_as_of,
        report_total=_decimal(report.get("report_total")),
        tally_buckets=tally_buckets,
        snapshot_company=snapshot_company,
        snapshot_as_of=snapshot_as_of,
        ledgers=_load_snapshot_parts(manifest, parts_dir or manifest_path.parent),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="Private snapshot manifest JSON")
    parser.add_argument("--report", type=Path, required=True, help="Private printed Tally report YAML")
    parser.add_argument("--parts-dir", type=Path, help="Directory containing declared JSON parts")
    args = parser.parse_args()
    try:
        result = reconcile_files(args.manifest, args.report, args.parts_dir)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Reconciliation blocked: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
