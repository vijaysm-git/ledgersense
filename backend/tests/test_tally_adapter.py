from __future__ import annotations

import threading
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from xml.etree import ElementTree

import pytest

from app.adapters.tally.connector import (
    TallyClient,
    TallyErrorResponse,
    TallyTimeout,
    TallyUnreachable,
)
from app.adapters.tally.capture import capture_requests
from app.adapters.tally.decode import decode_tally_response
from app.adapters.tally.guard import (
    CompanyIdentityMissing,
    CompanyMismatch,
    write_snapshot_after_company_check,
)
from app.adapters.tally.parse_debtor_ageing import parse_debtor_ageing
from app.adapters.tally.parse_ledgers import LedgerRecord, parse_debtor_ledgers
from app.adapters.tally.xml_templates import debtor_ledgers_request
from app.core import Ledger
from tools.capture import capture_to_directory


FIXTURES = Path(__file__).parent / "fixtures" / "tally"


class TallyHandler(BaseHTTPRequestHandler):
    response_body = b"<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER></ENVELOPE>"
    status_code = 200
    received: list[bytes] = []
    active_requests = 0
    max_active_requests = 0
    request_lock = threading.Lock()
    response_delay = 0.0
    response_chunks: tuple[bytes, ...] | None = None
    chunk_delay = 0.0

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        cls = type(self)
        with cls.request_lock:
            cls.received.append(body)
            cls.active_requests += 1
            cls.max_active_requests = max(cls.max_active_requests, cls.active_requests)
        time.sleep(cls.response_delay)
        chunks = cls.response_chunks or (cls.response_body,)
        self.send_response(cls.status_code)
        self.send_header("Content-Length", str(sum(map(len, chunks))))
        self.end_headers()
        try:
            for index, chunk in enumerate(chunks):
                self.wfile.write(chunk)
                self.wfile.flush()
                if index + 1 < len(chunks):
                    time.sleep(cls.chunk_delay)
        except BrokenPipeError:
            pass
        finally:
            with cls.request_lock:
                cls.active_requests -= 1

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def tally_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), TallyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    TallyHandler.response_body = b"<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER></ENVELOPE>"
    TallyHandler.status_code = 200
    TallyHandler.received = []
    TallyHandler.active_requests = 0
    TallyHandler.max_active_requests = 0
    TallyHandler.response_delay = 0.0
    TallyHandler.response_chunks = None
    TallyHandler.chunk_delay = 0.0
    try:
        yield server.server_port
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_tally_client_posts_export_xml_and_returns_bytes(tally_server: int) -> None:
    request_xml = debtor_ledgers_request().encode("utf-8")
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 1)) as client:
        response = client.post_xml(request_xml)
    assert response == TallyHandler.response_body
    assert TallyHandler.received == [request_xml]


def test_tally_client_rejects_non_export_before_sending(tally_server: int) -> None:
    request_xml = b"<ENVELOPE><HEADER><TALLYREQUEST>Import</TALLYREQUEST></HEADER></ENVELOPE>"
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 1)) as client:
        with pytest.raises(ValueError, match="read-only"):
            client.post_xml(request_xml)
    assert TallyHandler.received == []


def test_tally_client_serializes_concurrent_requests(tally_server: int) -> None:
    TallyHandler.response_delay = 0.05
    client = TallyClient("127.0.0.1", tally_server, timeouts=(1, 1))
    try:
        threads = [
            threading.Thread(target=client.post_xml, args=(debtor_ledgers_request(),))
            for _ in range(4)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        client.close()
    assert TallyHandler.max_active_requests == 1


def test_tally_client_surfaces_http_error(tally_server: int) -> None:
    TallyHandler.status_code = 400
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 1), max_attempts=1) as client:
        with pytest.raises(TallyErrorResponse, match="HTTP 400"):
            client.post_xml(debtor_ledgers_request())


def test_tally_client_raises_unreachable_after_mock_server_stops() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), TallyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_port
    server.shutdown()
    thread.join()
    server.server_close()
    with TallyClient("127.0.0.1", port, timeouts=(0.1, 0.1), max_attempts=1) as client:
        with pytest.raises(TallyUnreachable):
            client.post_xml(debtor_ledgers_request())


def test_tally_client_raises_timeout(tally_server: int) -> None:
    TallyHandler.response_delay = 0.05
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 0.001), max_attempts=1) as client:
        with pytest.raises(TallyTimeout):
            client.post_xml(debtor_ledgers_request())


def test_tally_client_raises_timeout_mid_response(tally_server: int) -> None:
    TallyHandler.response_chunks = (
        b"<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER><BODY>",
        b"</BODY></ENVELOPE>",
    )
    TallyHandler.chunk_delay = 0.05
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 0.005), max_attempts=1) as client:
        with pytest.raises(TallyTimeout):
            client.post_xml(debtor_ledgers_request())


@pytest.mark.parametrize(
    "response",
    [
        b"<ENVELOPE><BODY>",
        b"<ENVELOPE><BODY></ENVELOPE>",
    ],
)
def test_tally_client_rejects_truncated_or_malformed_xml(
    tally_server: int,
    response: bytes,
) -> None:
    TallyHandler.response_body = response
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 1), max_attempts=1) as client:
        with pytest.raises(TallyErrorResponse, match="malformed XML"):
            client.post_xml(debtor_ledgers_request())


def test_tally_client_uses_exponential_backoff_on_server_failures(tally_server: int) -> None:
    TallyHandler.status_code = 503
    delays: list[float] = []
    with TallyClient(
        "127.0.0.1",
        tally_server,
        timeouts=(1, 1),
        max_attempts=3,
        backoff_seconds=0.2,
        sleeper=delays.append,
    ) as client:
        with pytest.raises(TallyUnreachable, match="HTTP 503"):
            client.post_xml(debtor_ledgers_request())
    assert delays == [0.2, 0.4]


def test_tally_timeout_defaults_are_configured_for_office_server() -> None:
    client = TallyClient()
    try:
        assert client.timeouts == (3.0, 60.0)
    finally:
        client.close()


def test_existing_capture_helper_still_saves_raw_bytes_and_manifest(
    tmp_path: Path, tally_server: int
) -> None:
    request_dir = tmp_path / "requests"
    output_dir = tmp_path / "captures"
    request_dir.mkdir()
    request = debtor_ledgers_request().encode("utf-8")
    (request_dir / "debtors.xml").write_bytes(request)
    with TallyClient("127.0.0.1", tally_server, timeouts=(1, 1)) as client:
        manifest = capture_requests(client, request_dir, output_dir)
    saved = output_dir / manifest[0]["response_file"]
    assert saved.read_bytes() == TallyHandler.response_body
    assert manifest[0]["http_status"] == 200


def test_debtor_request_matches_verified_xml_snapshot() -> None:
    assert debtor_ledgers_request() == (
        "<ENVELOPE>\n"
        " <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE>"
        "<ID>DebtorLedgers</ID></HEADER>\n"
        " <BODY><DESC>\n"
        "  <STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT></STATICVARIABLES>\n"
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


def test_debtor_request_can_target_an_onboarded_company() -> None:
    request = debtor_ledgers_request("  North & South <Trading>  ")
    root = ElementTree.fromstring(request)
    assert root.findtext("./BODY/DESC/STATICVARIABLES/SVCURRENTCOMPANY") == (
        "North & South <Trading>"
    )
    assert "<SVCURRENTCOMPANY>North &amp; South &lt;Trading&gt;</SVCURRENTCOMPANY>" in request


def test_debtor_request_rejects_empty_target_company() -> None:
    with pytest.raises(ValueError, match="company name must not be empty"):
        debtor_ledgers_request("  ")


def test_capture_targets_onboarded_company_in_export_request(
    tmp_path: Path,
    tally_server: int,
) -> None:
    request_dir = tmp_path / "requests"
    request_dir.mkdir()
    (request_dir / "debtor_ledgers.xml").write_text(
        debtor_ledgers_request(),
        encoding="utf-8",
    )

    capture_to_directory(
        "127.0.0.1",
        tally_server,
        request_dir,
        tmp_path / "private",
        timeouts=(1, 1),
        company_name="Sample Company FY26",
    )

    sent_request = ElementTree.fromstring(TallyHandler.received[0])
    assert sent_request.findtext("./BODY/DESC/STATICVARIABLES/SVCURRENTCOMPANY") == (
        "Sample Company FY26"
    )


def test_capture_rejects_company_target_for_modified_request(
    tmp_path: Path,
    tally_server: int,
) -> None:
    request_dir = tmp_path / "requests"
    request_dir.mkdir()
    (request_dir / "debtor_ledgers.xml").write_text(
        debtor_ledgers_request().replace("ClosingBalance", "AlterID"),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="only be used with the verified DebtorLedgers request"):
        capture_to_directory(
            "127.0.0.1",
            tally_server,
            request_dir,
            tmp_path / "private",
            timeouts=(1, 1),
            company_name="Sample Company FY26",
        )

    assert TallyHandler.received == []


def test_decode_utf8_and_utf16_with_bom() -> None:
    xml = "<ENVELOPE><BODY>தமிழ்</BODY></ENVELOPE>"
    assert decode_tally_response(xml.encode("utf-8")) == xml
    assert decode_tally_response(xml.encode("utf-16")) == xml


def test_decode_removes_illegal_xml_control_character() -> None:
    decoded = decode_tally_response(b"<ENVELOPE><BODY>A\x01B</BODY></ENVELOPE>")
    assert decoded == "<ENVELOPE><BODY>AB</BODY></ENVELOPE>"


def test_parse_debtor_ledger_records_from_synthetic_fixture() -> None:
    records = parse_debtor_ledgers((FIXTURES / "debtor_ledgers.xml").read_bytes())
    assert records == [
        LedgerRecord(
            name="Customer One",
            group_name="SALEM",
            closing_balance=Decimal("-64729"),
            alter_id=12,
        ),
        LedgerRecord(
            name="Customer Two",
            group_name="ATTUR",
            closing_balance=Decimal("0"),
            alter_id=None,
        ),
        LedgerRecord(
            name="Customer Three",
            group_name="HOSUR",
            closing_balance=Decimal("100.50"),
            alter_id=14,
        ),
    ]
    assert -records[0].closing_balance == Decimal("64729")


def test_parser_accepts_question_mark_currency_and_padded_numbers() -> None:
    xml = (FIXTURES / "debtor_ledgers.xml").read_bytes()
    xml = xml.replace(b"-64729", b"  ? -64,729  ")
    records = parse_debtor_ledgers(xml)
    assert records[0].closing_balance == Decimal("-64729")


def test_changed_mock_response_is_observed_as_a_changed_snapshot(tally_server: int) -> None:
    def response(balance: str, alter_id: int) -> bytes:
        return (
            "<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER><BODY><DATA><COLLECTION>"
            f'<LEDGER NAME="Synthetic Customer"><PARENT>Synthetic Group</PARENT>'
            f"<CLOSINGBALANCE>{balance}</CLOSINGBALANCE><ALTERID>{alter_id}</ALTERID></LEDGER>"
            "</COLLECTION></DATA></BODY></ENVELOPE>"
        ).encode()

    client = TallyClient("127.0.0.1", tally_server, timeouts=(1, 1), max_attempts=1)
    try:
        TallyHandler.response_body = response("-100", 1)
        before = parse_debtor_ledgers(client.post_xml(debtor_ledgers_request()))
        TallyHandler.response_body = response("-125", 2)
        after = parse_debtor_ledgers(client.post_xml(debtor_ledgers_request()))
    finally:
        client.close()
    assert before[0].closing_balance == Decimal("-100")
    assert after[0].closing_balance == Decimal("-125")


def test_company_guard_writer_is_not_called_for_missing_or_changed_identity() -> None:
    responses = (
        b"<ENVELOPE><BODY /></ENVELOPE>",
        b"<ENVELOPE><BODY><STATICVARIABLES>"
        b"<SVCURRENTCOMPANY>Different Synthetic Company</SVCURRENTCOMPANY>"
        b"</STATICVARIABLES></BODY></ENVELOPE>",
    )
    for response, error in ((responses[0], CompanyIdentityMissing), (responses[1], CompanyMismatch)):
        calls: list[str] = []
        with pytest.raises(error):
            write_snapshot_after_company_check(
                response,
                "Synthetic Company",
                lambda: calls.append("written"),
            )
        assert calls == []


def test_company_guard_writer_runs_only_after_verified_identity() -> None:
    response = (
        b"<ENVELOPE><BODY><STATICVARIABLES>"
        b"<SVCURRENTCOMPANY>Synthetic Company</SVCURRENTCOMPANY>"
        b"</STATICVARIABLES></BODY></ENVELOPE>"
    )
    calls: list[str] = []
    result = write_snapshot_after_company_check(
        response,
        "Synthetic Company",
        lambda: calls.append("written") or "snapshot-id",
    )
    assert result == "snapshot-id"
    assert calls == ["written"]


def test_company_guard_rejects_empty_company_names() -> None:
    response = (
        b"<ENVELOPE><BODY><STATICVARIABLES>"
        b"<SVCURRENTCOMPANY>  </SVCURRENTCOMPANY>"
        b"</STATICVARIABLES></BODY></ENVELOPE>"
    )
    with pytest.raises(CompanyIdentityMissing, match="exactly one non-empty"):
        write_snapshot_after_company_check(response, "Synthetic Company", lambda: None)


def test_parse_debtor_ledgers_rejects_tally_error_response() -> None:
    xml = b"<ENVELOPE><HEADER><STATUS>0</STATUS></HEADER><BODY><LINEERROR>Bad request</LINEERROR></BODY></ENVELOPE>"
    with pytest.raises(TallyErrorResponse, match="Bad request"):
        parse_debtor_ledgers(xml)


def _debtor_ageing_xml(accounts: list[tuple[str, list[tuple[str, str]]]]) -> bytes:
    blocks = []
    for name, balances in accounts:
        blocks.append(
            f"<DSPACCNAME><DSPDISPNAME>{name}</DSPDISPNAME></DSPACCNAME>"
        )
        blocks.extend(
            "<DSPACCINFO>"
            f"<DSPCLDRAMT><DSPCLDRAMTA>{debit}</DSPCLDRAMTA></DSPCLDRAMT>"
            f"<DSPCLCRAMT><DSPCLCRAMTA>{credit}</DSPCLCRAMTA></DSPCLCRAMT>"
            "</DSPACCINFO>"
            for debit, credit in balances
        )
    return f"<ENVELOPE>{''.join(blocks)}</ENVELOPE>".encode()


def test_parse_debtor_ageing_maps_synthetic_report_buckets() -> None:
    xml = _debtor_ageing_xml(
        [
            (
                "Customer One",
                [
                    ("-220.00", "0"),
                    ("-100", "0"),
                    ("-50", "0"),
                    ("-40", "0"),
                    ("-30", "0"),
                    ("0", "0"),
                ],
            ),
            (
                "Customer Two",
                [
                    (" ? 1,000.00 Dr  ", " 200.00 Cr "),
                    ("400", "100"),
                    ("200", "0"),
                    ("100", "0"),
                    ("150", "0"),
                    ("50", "0"),
                ],
            ),
        ]
    )

    records = parse_debtor_ageing(xml)

    assert records == [
        Ledger(
            ledger_name="Customer One",
            party_name="Customer One",
            total=Decimal("220"),
            current=Decimal("100"),
            days_1_30=Decimal("0"),
            days_31_60=Decimal("50"),
            days_61_90=Decimal("40"),
            over_90=Decimal("30"),
            ageing_available=True,
        ),
        Ledger(
            ledger_name="Customer Two",
            party_name="Customer Two",
            total=Decimal("800"),
            current=Decimal("350"),
            days_1_30=Decimal("0"),
            days_31_60=Decimal("200"),
            days_61_90=Decimal("100"),
            over_90=Decimal("150"),
            ageing_available=True,
        ),
    ]


def test_parse_debtor_ageing_rejects_non_reconciling_buckets() -> None:
    xml = _debtor_ageing_xml(
        [("Customer One", [("100", "0"), ("10", "0"), ("20", "0"), ("30", "0"), ("10", "0"), ("0", "0")])]
    )

    with pytest.raises(TallyErrorResponse, match="do not reconcile"):
        parse_debtor_ageing(xml)


def test_parse_debtor_ageing_rejects_incomplete_record() -> None:
    xml = b"""<ENVELOPE>
      <DSPACCNAME><DSPDISPNAME>Customer One</DSPDISPNAME></DSPACCNAME>
      <DSPACCINFO><DSPCLDRAMT><DSPCLDRAMTA>0</DSPCLDRAMTA></DSPCLDRAMT>
        <DSPCLCRAMT><DSPCLCRAMTA>0</DSPCLCRAMTA></DSPCLCRAMT></DSPACCINFO>
    </ENVELOPE>"""

    with pytest.raises(TallyErrorResponse, match="incomplete ageing record"):
        parse_debtor_ageing(xml)


def test_parse_debtor_ageing_rejects_invalid_amount() -> None:
    xml = _debtor_ageing_xml(
        [("Customer One", [("bad", "0"), ("0", "0"), ("0", "0"), ("0", "0"), ("0", "0"), ("0", "0")])]
    )

    with pytest.raises(TallyErrorResponse, match="invalid amount"):
        parse_debtor_ageing(xml)


def test_parse_debtor_ageing_rejects_tally_error_response() -> None:
    xml = b"<ENVELOPE><HEADER><STATUS>0</STATUS></HEADER><BODY><LINEERROR>Bad request</LINEERROR></BODY></ENVELOPE>"

    with pytest.raises(TallyErrorResponse, match="Bad request"):
        parse_debtor_ageing(xml)


def test_private_real_debtor_capture_when_available() -> None:
    private_capture = Path(__file__).parent / "fixtures" / "private" / "resp4.xml"
    if not private_capture.exists():
        pytest.skip("Private real Tally capture is not present.")
    records = parse_debtor_ledgers(private_capture.read_bytes())
    assert len(records) == 446
    assert sum(record.closing_balance != 0 for record in records) == 81
    assert sum((record.closing_balance for record in records), Decimal(0)) == Decimal("-2385389")
