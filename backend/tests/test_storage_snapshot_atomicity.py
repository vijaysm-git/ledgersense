from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.core import Ledger
from app.storage import db


def test_failed_snapshot_insert_keeps_previous_latest_snapshot(monkeypatch):
    previous = {
        "id": 7,
        "created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        "source_name": "synthetic-previous.csv",
        "rows_json": [],
    }

    class FakeConnection:
        def __init__(self):
            self.pending = None

        def __enter__(self):
            return self

        def __exit__(self, exception_type, _exception, _traceback):
            if exception_type is None and self.pending is not None:
                previous.update(self.pending)
            self.pending = None
            return False

        def execute(self, query, _params=()):
            if query.lstrip().startswith("INSERT INTO snapshots"):
                self.pending = {
                    "id": 8,
                    "created_at": datetime.now(timezone.utc),
                    "source_name": "synthetic-failed.csv",
                    "rows_json": [],
                }
                raise RuntimeError("injected snapshot write failure")
            return self

        def fetchone(self):
            return previous.copy()

    monkeypatch.setattr(db, "_connect", FakeConnection)
    row = Ledger(
        ledger_name="Synthetic ledger",
        party_name="Synthetic group",
        total=Decimal("1"),
        current=Decimal("1"),
        days_1_30=Decimal("0"),
        days_31_60=Decimal("0"),
        days_61_90=Decimal("0"),
        over_90=Decimal("0"),
    )

    with pytest.raises(RuntimeError, match="injected"):
        db.save_snapshot("synthetic-failed.csv", [row])

    assert db.latest_snapshot()["id"] == 7
    assert db.latest_snapshot()["source_name"] == "synthetic-previous.csv"
