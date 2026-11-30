"""Company identity guard for Tally XML responses."""

from __future__ import annotations

from typing import Callable, TypeVar
from xml.etree import ElementTree

from .decode import decode_tally_response


class CompanyMismatch(ValueError):
    """Raised when a Tally response belongs to a different configured company."""


class CompanyIdentityMissing(ValueError):
    """Raised when a response does not carry a usable Tally company identity."""


_SnapshotResult = TypeVar("_SnapshotResult")


def validate_company(xml_response: bytes | str, expected_company: str) -> str:
    if not expected_company.strip():
        raise ValueError("Expected Tally company name must not be empty.")
    try:
        response_text = (
            decode_tally_response(xml_response)
            if isinstance(xml_response, bytes)
            else decode_tally_response(xml_response.encode("utf-8"))
        )
        root = ElementTree.fromstring(response_text)
    except (ElementTree.ParseError, UnicodeError) as exc:
        raise CompanyIdentityMissing("Cannot read company identity from malformed Tally XML.") from exc

    companies = [
        (node.text or "").strip()
        for node in root.findall(".//STATICVARIABLES/SVCURRENTCOMPANY")
        if (node.text or "").strip()
    ]
    if len(companies) != 1:
        raise CompanyIdentityMissing(
            "Tally response must contain exactly one non-empty SVCURRENTCOMPANY."
        )
    actual_company = companies[0]
    if actual_company != expected_company.strip():
        raise CompanyMismatch(
            f"Tally company {actual_company!r} does not match configured company "
            f"{expected_company.strip()!r}."
        )
    return actual_company


def write_snapshot_after_company_check(
    xml_response: bytes | str,
    expected_company: str,
    write_snapshot: Callable[[], _SnapshotResult],
) -> _SnapshotResult:
    validate_company(xml_response, expected_company)
    return write_snapshot()
