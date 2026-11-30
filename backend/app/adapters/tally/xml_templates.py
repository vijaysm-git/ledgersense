"""Verified, read-only Tally XML request templates."""

from __future__ import annotations

from xml.sax.saxutils import escape


def debtor_ledgers_request(company_name: str | None = None) -> str:
    if company_name is not None:
        company_name = company_name.strip()
        if not company_name:
            raise ValueError("Tally company name must not be empty.")
        company_variable = (
            f"<SVCURRENTCOMPANY>{escape(company_name)}</SVCURRENTCOMPANY>"
        )
    else:
        company_variable = ""

    return (
        "<ENVELOPE>\n"
        " <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE>"
        "<ID>DebtorLedgers</ID></HEADER>\n"
        " <BODY><DESC>\n"
        "  <STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>"
        f"{company_variable}</STATICVARIABLES>\n"
        "  <TDL><TDLMESSAGE>\n"
        '   <COLLECTION NAME="DebtorLedgers" ISMODIFY="No">\n'
        "    <TYPE>Ledger</TYPE>\n"
        "    <CHILDOF>Sundry Debtors</CHILDOF>\n"
        "    <BELONGSTO>Yes</BELONGSTO>\n"
        "    <FETCH>Name, Parent, ClosingBalance, AlterID</FETCH>\n"
        "   </COLLECTION>\n"
        "  </TDLMESSAGE></TDL>\n"
        " </DESC></BODY>\n"
        "</ENVELOPE>"
    )
