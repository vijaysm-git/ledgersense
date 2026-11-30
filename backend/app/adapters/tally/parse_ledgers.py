"""Map the verified Tally debtor-ledger collection to adapter records."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

from .decode import decode_tally_response
from .connector import TallyErrorResponse


@dataclass(frozen=True)
class LedgerRecord:
    name: str
    group_name: str
    closing_balance: Decimal
    alter_id: int | None

    @property
    def amount_owed(self) -> Decimal:
        """Debtor ledger balances are negative in Tally; owed amount is their negation."""
        return -self.closing_balance


def _parse_decimal(value: str) -> Decimal:
    normalized = "".join(value.replace("?", "").replace(",", "").split())
    if not normalized:
        return Decimal(0)
    try:
        amount = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid Tally closing balance: {value!r}") from exc
    if not amount.is_finite():
        raise ValueError(f"Invalid non-finite Tally closing balance: {value!r}")
    return amount


def parse_debtor_ledgers(xml_response: bytes | str) -> list[LedgerRecord]:
    response_text = (
        decode_tally_response(xml_response)
        if isinstance(xml_response, bytes)
        else decode_tally_response(xml_response.encode("utf-8"))
    )
    try:
        root = ElementTree.fromstring(response_text)
    except ElementTree.ParseError as exc:
        raise TallyErrorResponse("Tally returned malformed XML.") from exc

    status = root.findtext("./HEADER/STATUS")
    line_errors = [
        (element.text or "").strip()
        for element in root.findall(".//LINEERROR")
        if (element.text or "").strip()
    ]
    if status != "1" or line_errors:
        details = "; ".join(line_errors) or f"STATUS was {status!r}"
        raise TallyErrorResponse(f"Tally rejected the debtor-ledger request: {details}")

    records: list[LedgerRecord] = []
    for ledger in root.findall("./BODY/DATA/COLLECTION/LEDGER"):
        name = (ledger.get("NAME") or "").strip()
        if not name:
            raise TallyErrorResponse("Tally returned a debtor ledger without a NAME attribute.")
        group_name = (ledger.findtext("PARENT") or "").strip()
        closing_balance = _parse_decimal(ledger.findtext("CLOSINGBALANCE") or "")
        alter_id_text = (ledger.findtext("ALTERID") or "").strip()
        try:
            alter_id = int(alter_id_text) if alter_id_text else None
        except ValueError as exc:
            raise TallyErrorResponse(
                f"Tally returned an invalid ALTERID for ledger {name!r}."
            ) from exc
        records.append(
            LedgerRecord(
                name=name,
                group_name=group_name,
                closing_balance=closing_balance,
                alter_id=alter_id,
            )
        )
    return records
