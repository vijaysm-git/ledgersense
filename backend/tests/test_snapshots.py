from decimal import Decimal

import pytest

from app.core import Ledger, diff_ledger_snapshots


def ledger(name, total, current, over_90, party=None):
    return Ledger(
        ledger_name=name,
        party_name=party or name,
        total=Decimal(str(total)),
        current=Decimal(str(current)),
        days_1_30=Decimal("0"),
        days_31_60=Decimal("0"),
        days_61_90=Decimal("0"),
        over_90=Decimal(str(over_90)),
    )


def test_diff_reports_exactly_one_known_bucket_change():
    previous = [
        ledger("Account A", "100.00", "100.00", "0.00"),
        ledger("Account B", "200.00", "0.00", "200.00"),
    ]
    current = [
        ledger("Account A", "100.00", "75.00", "25.00"),
        ledger("Account B", "200.00", "0.00", "200.00"),
    ]

    result = diff_ledger_snapshots(previous, current)

    assert result == {
        "added": [],
        "removed": [],
        "changed": [
            {
                "ledger_name": "Account A",
                "changes": {
                    "current": {"from": "100.00", "to": "75.00"},
                    "over_90": {"from": "0.00", "to": "25.00"},
                },
            }
        ],
        "summary": {"added": 0, "removed": 0, "changed": 1, "unchanged": 1},
    }


def test_diff_reports_one_known_balance_change():
    previous = [ledger("Synthetic account", "100.00", "100.00", "0.00")]
    current = [ledger("Synthetic account", "101.00", "100.00", "0.00")]

    result = diff_ledger_snapshots(previous, current)

    assert result["changed"] == [
        {
            "ledger_name": "Synthetic account",
            "changes": {"total": {"from": "100.00", "to": "101.00"}},
        }
    ]
    assert result["summary"] == {"added": 0, "removed": 0, "changed": 1, "unchanged": 0}


def test_diff_reports_additions_removals_and_group_changes():
    previous = [
        ledger("Keep", 100, 100, 0, "Old Group"),
        ledger("Remove", 50, 0, 50),
    ]
    current = [
        ledger("Keep", 100, 100, 0, "New Group"),
        ledger("Add", 25, 25, 0),
    ]

    result = diff_ledger_snapshots(previous, current)

    assert [item["ledger_name"] for item in result["added"]] == ["Add"]
    assert [item["ledger_name"] for item in result["removed"]] == ["Remove"]
    assert result["changed"] == [
        {
            "ledger_name": "Keep",
            "changes": {"party_name": {"from": "Old Group", "to": "New Group"}},
        }
    ]
    assert result["summary"] == {"added": 1, "removed": 1, "changed": 1, "unchanged": 0}


@pytest.mark.parametrize(
    "ledgers, message",
    [
        ([ledger("Account", 1, 1, 0), ledger(" account ", 2, 2, 0)], "duplicate"),
        ([ledger("  ", 1, 1, 0)], "blank"),
    ],
)
def test_diff_rejects_ambiguous_ledger_identity(ledgers, message):
    with pytest.raises(ValueError, match=message):
        diff_ledger_snapshots([], ledgers)
