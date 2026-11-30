from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.compare_tally_captures import compare_captures


def _capture(
    path: Path,
    records: list[tuple[str, str | None]],
    company: str | None = "Synthetic Company",
) -> None:
    ledgers = []
    for name, alter_id in records:
        alter = f"<ALTERID>{alter_id}</ALTERID>" if alter_id is not None else ""
        ledgers.append(
            f'<LEDGER NAME="{name}"><PARENT>Synthetic Group</PARENT>{alter}</LEDGER>'
        )
    company_identity = (
        f"<DESC><STATICVARIABLES><SVCURRENTCOMPANY>{company}</SVCURRENTCOMPANY></STATICVARIABLES></DESC>"
        if company is not None
        else ""
    )
    path.write_text(
        f"<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER><BODY>{company_identity}<DATA><COLLECTION>"
        f"{''.join(ledgers)}</COLLECTION></DATA></BODY></ENVELOPE>",
        encoding="utf-8",
    )


def test_capture_comparison_reports_alterid_counts_without_business_values(tmp_path: Path) -> None:
    first = tmp_path / "first.xml"
    second = tmp_path / "second.xml"
    _capture(first, [("Synthetic One", "10"), ("Synthetic Two", "20"), ("Synthetic Three", None)])
    _capture(second, [("Synthetic One", "10"), ("Synthetic Two", "21"), ("Synthetic Three", "30")])

    result = compare_captures(first, second)
    serialized = json.dumps(result)

    assert result["matched_ledgers"] == 3
    assert result["alterid"] == {
        "comparison": "available",
        "stable": 1,
        "changed": 1,
        "missing": 1,
    }
    assert result["guid"]["first_nodes"] == 0
    assert "blocked" in result["guid"]["comparison"]
    assert "Synthetic One" not in serialized
    assert "10" not in serialized


@pytest.mark.parametrize(
    "xml",
    [
        "<ENVELOPE><HEADER><STATUS>0</STATUS></HEADER></ENVELOPE>",
        "<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER></ENVELOPE>",
    ],
)
def test_capture_comparison_blocks_error_or_empty_capture(tmp_path: Path, xml: str) -> None:
    first = tmp_path / "first.xml"
    second = tmp_path / "second.xml"
    first.write_text(xml, encoding="utf-8")
    _capture(second, [("Synthetic One", "1")])

    with pytest.raises(ValueError):
        compare_captures(first, second)


def test_capture_comparison_blocks_alterid_when_company_is_unverified(tmp_path: Path) -> None:
    first = tmp_path / "first.xml"
    second = tmp_path / "second.xml"
    _capture(first, [("Synthetic One", "1")], company=None)
    _capture(second, [("Synthetic One", "1")])

    result = compare_captures(first, second)

    assert result["company_identity"] == "unverified or different"
    assert result["alterid"]["comparison"].startswith("blocked")
    assert result["alterid"]["stable"] is None
