"""Deterministic comparisons between complete ledger snapshots."""

from __future__ import annotations

from .engine import Ledger


_AMOUNT_FIELDS = (
    ("total", "total"),
    ("current", "current"),
    ("days_1_30", "1_30"),
    ("days_31_60", "31_60"),
    ("days_61_90", "61_90"),
    ("over_90", "over_90"),
)


def _index_ledgers(ledgers: list[Ledger]) -> dict[str, Ledger]:
    indexed: dict[str, Ledger] = {}
    for ledger in ledgers:
        key = ledger.ledger_name.strip().casefold()
        if not key:
            raise ValueError("Snapshot ledger names must not be blank.")
        if key in indexed:
            raise ValueError(f"Snapshot contains duplicate ledger name: {ledger.ledger_name!r}.")
        indexed[key] = ledger
    return indexed


def _ledger_json(ledger: Ledger) -> dict:
    return {
        "ledger_name": ledger.ledger_name,
        "party_name": ledger.party_name,
        "total": str(ledger.total),
        "ageing_available": ledger.ageing_available,
        "buckets": {name: str(amount) for name, amount in ledger.bucket_values().items()},
    }


def _ledger_changes(previous: Ledger, current: Ledger) -> dict[str, dict[str, object]]:
    changes: dict[str, dict[str, object]] = {}
    if previous.party_name != current.party_name:
        changes["party_name"] = {"from": previous.party_name, "to": current.party_name}
    if previous.ageing_available != current.ageing_available:
        changes["ageing_available"] = {
            "from": previous.ageing_available,
            "to": current.ageing_available,
        }

    previous_buckets = previous.bucket_values()
    current_buckets = current.bucket_values()
    for field, bucket in _AMOUNT_FIELDS:
        previous_value = previous.total if field == "total" else previous_buckets[bucket]
        current_value = current.total if field == "total" else current_buckets[bucket]
        if previous_value != current_value:
            changes[field] = {
                "from": str(previous_value),
                "to": str(current_value),
            }
    return changes


def diff_ledger_snapshots(previous: list[Ledger], current: list[Ledger]) -> dict:
    """Return exact additions, removals, and field changes between two snapshots."""
    previous_by_name = _index_ledgers(previous)
    current_by_name = _index_ledgers(current)

    added = [
        _ledger_json(current_by_name[key])
        for key in sorted(current_by_name.keys() - previous_by_name.keys())
    ]
    removed = [
        _ledger_json(previous_by_name[key])
        for key in sorted(previous_by_name.keys() - current_by_name.keys())
    ]
    changed = []
    for key in sorted(previous_by_name.keys() & current_by_name.keys()):
        before = previous_by_name[key]
        after = current_by_name[key]
        fields = _ledger_changes(before, after)
        if fields:
            changed.append({"ledger_name": after.ledger_name, "changes": fields})

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "summary": {
            "added": len(added),
            "removed": len(removed),
            "changed": len(changed),
            "unchanged": len(previous_by_name.keys() & current_by_name.keys()) - len(changed),
        },
    }
