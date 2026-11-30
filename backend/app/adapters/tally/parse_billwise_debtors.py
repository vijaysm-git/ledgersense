"""Bill-wise debtor parsing is blocked pending a verified live Tally sample."""

from __future__ import annotations

from ...core.engine import Ledger


def parse_billwise_debtor_ageing(xml_response: bytes | str) -> list[Ledger]:
    raise NotImplementedError(
        "Bill-wise debtor ageing is not implemented; provide a verified live Tally response "
        "and approved request structure before adding parsing logic."
    )
