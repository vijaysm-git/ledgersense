"""Parse the synthetic Group Outstandings XML shape; live debtor ageing is unverified."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

from ...core.engine import Ledger
from .connector import TallyErrorResponse
from .decode import decode_tally_response

_AGEING_BLOCKS_PER_LEDGER = 6
_AMOUNT_PATTERN = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)")


def _parse_amount(value: str | None) -> Decimal:
    text = (value or "").strip()
    if not text or text == "-":
        return Decimal("0")
    text = (
        text.replace(",", "")
        .replace("₹", "")
        .replace("?", "")
        .strip()
    )
    text = re.sub(r"\s*(?:dr|cr)\s*$", "", text, flags=re.IGNORECASE).strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1].strip()
    if not _AMOUNT_PATTERN.fullmatch(text):
        raise TallyErrorResponse("Tally returned an invalid amount in the debtor-ageing report.")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise TallyErrorResponse(
            "Tally returned an invalid amount in the debtor-ageing report."
        ) from exc
    if not amount.is_finite():
        raise TallyErrorResponse(
            "Tally returned a non-finite amount in the debtor-ageing report."
        )
    return abs(amount)


def _read_debit_credit(info: ElementTree.Element) -> Decimal:
    debit_value = info.find("./DSPCLDRAMT/DSPCLDRAMTA")
    credit_value = info.find("./DSPCLCRAMT/DSPCLCRAMTA")
    if debit_value is None or credit_value is None:
        raise TallyErrorResponse(
            "Tally returned an incomplete debit/credit block in the debtor-ageing report."
        )
    return _parse_amount(debit_value.text) - _parse_amount(credit_value.text)


def parse_debtor_ageing(xml_response: bytes | str) -> list[Ledger]:
    """Map the existing synthetic Group Outstandings shape to app ageing buckets."""
    response_text = (
        decode_tally_response(xml_response)
        if isinstance(xml_response, bytes)
        else decode_tally_response(xml_response.encode("utf-8"))
    )
    try:
        root = ElementTree.fromstring(response_text)
    except ElementTree.ParseError as exc:
        raise TallyErrorResponse("Tally returned malformed debtor-ageing XML.") from exc

    status = root.findtext("./HEADER/STATUS")
    line_errors = [
        (element.text or "").strip()
        for element in root.findall(".//LINEERROR")
        if (element.text or "").strip()
    ]
    if line_errors or (status is not None and status != "1"):
        details = "; ".join(line_errors) or f"STATUS was {status!r}"
        raise TallyErrorResponse(f"Tally rejected the debtor-ageing report: {details}")

    children = list(root)
    records: list[Ledger] = []
    seen_names: set[str] = set()
    index = 0
    while index < len(children):
        name_node = children[index]
        if name_node.tag != "DSPACCNAME":
            raise TallyErrorResponse(
                "Tally returned an unexpected element in the debtor-ageing report."
            )
        name = (name_node.findtext("./DSPDISPNAME") or "").strip()
        if not name:
            raise TallyErrorResponse(
                "Tally returned a debtor-ageing record without a ledger name."
            )
        normalized_name = name.casefold()
        if normalized_name in seen_names:
            raise TallyErrorResponse(
                "Tally returned duplicate ledger names in the debtor-ageing report."
            )
        seen_names.add(normalized_name)

        start = index + 1
        end = start + _AGEING_BLOCKS_PER_LEDGER
        info_blocks = children[start:end]
        if (
            len(info_blocks) != _AGEING_BLOCKS_PER_LEDGER
            or any(block.tag != "DSPACCINFO" for block in info_blocks)
        ):
            raise TallyErrorResponse(
                "Tally returned an incomplete ageing record in the debtor-ageing report."
            )

        pending_bills, under_29, days_29_60, days_60_90, over_90, on_account = (
            _read_debit_credit(block) for block in info_blocks
        )
        current = under_29 + on_account
        if abs(current + days_29_60 + days_60_90 + over_90 - pending_bills) > Decimal("0.01"):
            raise TallyErrorResponse(
                "Tally debtor-ageing buckets do not reconcile to pending bills."
            )

        records.append(
            Ledger(
                ledger_name=name,
                party_name=name,
                total=pending_bills,
                current=current,
                days_1_30=Decimal("0"),
                days_31_60=days_29_60,
                days_61_90=days_60_90,
                over_90=over_90,
                ageing_available=True,
            )
        )
        index = end

    if not records:
        raise TallyErrorResponse("Tally returned no debtor-ageing ledger records.")
    return records
