"""Compare verified debtor-ledger capture identifiers without displaying business data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree


def _read_capture(path: Path) -> tuple[dict[str, str | None], int, str | None]:
    try:
        root = ElementTree.fromstring(path.read_bytes())
    except (OSError, ElementTree.ParseError) as exc:
        raise ValueError("Both inputs must be readable, well-formed Tally XML captures.") from exc

    if root.findtext("./HEADER/STATUS") != "1":
        raise ValueError("Both inputs must be successful Tally Export responses.")

    companies = [
        (element.text or "").strip()
        for element in root.findall(".//STATICVARIABLES/SVCURRENTCOMPANY")
        if (element.text or "").strip()
    ]
    company = companies[0] if len(companies) == 1 else None

    records: dict[str, str | None] = {}
    for ledger in root.findall("./BODY/DATA/COLLECTION/LEDGER"):
        name = (ledger.get("NAME") or "").strip()
        if not name or name.casefold() in records:
            raise ValueError("A capture has a missing or duplicate ledger identity.")
        alter_id = (ledger.findtext("ALTERID") or "").strip() or None
        if alter_id is not None and not alter_id.isdecimal():
            raise ValueError("A capture has a non-numeric ALTERID.")
        records[name.casefold()] = alter_id

    if not records:
        raise ValueError("A capture contains no ledger records in the verified collection structure.")

    guid_nodes = sum(
        1
        for element in root.iter()
        if element.tag.rsplit("}", 1)[-1].upper() == "GUID"
    )
    return records, guid_nodes, company


def compare_captures(first_path: Path, second_path: Path) -> dict[str, object]:
    first, first_guid_nodes, first_company = _read_capture(first_path)
    second, second_guid_nodes, second_company = _read_capture(second_path)
    same_company = first_company is not None and first_company == second_company
    if same_company:
        shared = first.keys() & second.keys()
        alterid = {
            "comparison": "available",
            "stable": sum(1 for key in shared if first[key] is not None and first[key] == second[key]),
            "changed": sum(
                1
                for key in shared
                if first[key] is not None and second[key] is not None and first[key] != second[key]
            ),
            "missing": sum(1 for key in shared if first[key] is None or second[key] is None),
        }
        matched_ledgers = len(shared)
        unmatched_ledgers = len(first.keys() ^ second.keys())
    else:
        alterid = {
            "comparison": "blocked: captures do not establish the same company identity",
            "stable": None,
            "changed": None,
            "missing": None,
        }
        matched_ledgers = None
        unmatched_ledgers = None

    guid_status = (
        "blocked: GUID is absent from both verified captures"
        if first_guid_nodes == 0 and second_guid_nodes == 0
        else "blocked: GUID-to-ledger structure has not been verified"
    )
    return {
        "ledger_counts": {"first": len(first), "second": len(second)},
        "company_identity": "same" if same_company else "unverified or different",
        "matched_ledgers": matched_ledgers,
        "unmatched_ledgers": unmatched_ledgers,
        "alterid": alterid,
        "guid": {
            "first_nodes": first_guid_nodes,
            "second_nodes": second_guid_nodes,
            "comparison": guid_status,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path, help="First private Tally XML capture")
    parser.add_argument("second", type=Path, help="Second private Tally XML capture")
    args = parser.parse_args()
    try:
        result = compare_captures(args.first, args.second)
    except ValueError as exc:
        parser.exit(1, f"Comparison blocked: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
