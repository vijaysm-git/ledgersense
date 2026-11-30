import hashlib
import json
from decimal import Decimal

import pytest
import yaml

from app.core import Ledger, SnapshotIncompleteError
from tools.reconcile_tally_snapshot import reconcile_files


COMPANY = "Synthetic Demo Company"
AS_OF = "2026-03-31"


def make_ledger(total="100.00", over_90="40.00"):
    return Ledger(
        ledger_name="Synthetic ledger",
        party_name="Synthetic group",
        total=Decimal(total),
        current=Decimal("30.00"),
        days_1_30=Decimal("0.00"),
        days_31_60=Decimal("20.00"),
        days_61_90=Decimal("10.00"),
        over_90=Decimal(over_90),
    )


def write_inputs(tmp_path, ledgers, *, company=COMPANY, as_of=AS_OF, part_checksum=None):
    rows = []
    for ledger in ledgers:
        row = ledger.as_json()
        row["total"] = str(ledger.total)
        row["buckets"] = {name: str(amount) for name, amount in ledger.bucket_values().items()}
        rows.append(row)
    content = json.dumps(rows).encode()
    part_path = tmp_path / "ledgers.json"
    part_path.write_bytes(content)
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "company": company,
                "as_of": as_of,
                "parts": [
                    {
                        "file": "ledgers.json",
                        "sha256": part_checksum or hashlib.sha256(content).hexdigest(),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "report.yaml").write_text(
        yaml.safe_dump(
            {
                "company": COMPANY,
                "as_of": AS_OF,
                "report_total": "100.00",
                "buckets": {
                    "pending_bills": "100.00",
                    "under_29": "25.00",
                    "days_29_60": "20.00",
                    "days_60_90": "10.00",
                    "over_90": "40.00",
                    "on_account": "5.00",
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return tmp_path / "manifest.json", tmp_path / "report.yaml"


def test_reconciliation_compares_synthetic_report_and_snapshot_exactly(tmp_path):
    manifest, report = write_inputs(tmp_path, [make_ledger()])

    result = reconcile_files(manifest, report)

    assert result["matches"] is True
    assert result["differences"] == []
    assert result["metrics"]["current"] == {
        "expected": "30.00",
        "actual": "30.00",
        "difference": "0.00",
    }
    assert result["metrics"]["1_30"]["expected"] == "0"


def test_reconciliation_reports_each_difference_to_the_cent(tmp_path):
    manifest, report = write_inputs(tmp_path, [make_ledger("100.01", "40.01")])

    result = reconcile_files(manifest, report)

    assert result["matches"] is False
    assert [item["metric"] for item in result["differences"]] == ["report_total", "over_90"]
    assert [item["difference"] for item in result["differences"]] == ["0.01", "0.01"]


@pytest.mark.parametrize(
    ("company", "as_of", "message"),
    [
        ("Different Synthetic Company", AS_OF, "company identities must match"),
        (COMPANY, "2026-04-01", "dates must match"),
    ],
)
def test_reconciliation_rejects_company_or_date_mismatch(tmp_path, company, as_of, message):
    manifest, report = write_inputs(tmp_path, [make_ledger()], company=company, as_of=as_of)

    with pytest.raises(ValueError, match=message):
        reconcile_files(manifest, report)


def test_reconciliation_blocks_missing_declared_part(tmp_path):
    manifest, report = write_inputs(tmp_path, [make_ledger()])
    (tmp_path / "ledgers.json").unlink()

    with pytest.raises(SnapshotIncompleteError, match="missing"):
        reconcile_files(manifest, report)


def test_reconciliation_blocks_checksum_mismatch(tmp_path):
    manifest, report = write_inputs(tmp_path, [make_ledger()], part_checksum="0" * 64)

    with pytest.raises(SnapshotIncompleteError, match="SHA-256"):
        reconcile_files(manifest, report)


def test_reconciliation_rejects_float_amounts_in_private_report(tmp_path):
    manifest, report = write_inputs(tmp_path, [make_ledger()])
    data = yaml.safe_load(report.read_text(encoding="utf-8"))
    data["buckets"]["under_29"] = 25.0
    report.write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(ValueError, match="exact YAML integers or quoted decimal strings"):
        reconcile_files(manifest, report)


def test_reconciliation_rejects_float_snapshot_amounts(tmp_path):
    manifest, report = write_inputs(tmp_path, [make_ledger()])
    rows = json.loads((tmp_path / "ledgers.json").read_text(encoding="utf-8"))
    rows[0]["total"] = 100.0
    content = json.dumps(rows).encode()
    (tmp_path / "ledgers.json").write_bytes(content)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["parts"][0]["sha256"] = hashlib.sha256(content).hexdigest()
    manifest.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="valid ledger rows"):
        reconcile_files(manifest, report)
