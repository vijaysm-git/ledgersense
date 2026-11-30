from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

from app.adapters.tally.connector import TallyClient, TallyErrorResponse
from app.adapters.tally.guard import CompanyMismatch, validate_company
from app.adapters.tally.parse_ledgers import parse_debtor_ledgers
from app.adapters.tally.xml_templates import debtor_ledgers_request
from tools import capture as capture_tool
from tools.capture import capture_to_directory
from tools.mock_tally_server import create_server

FIXTURES = Path(__file__).parent / "fixtures" / "tally"


def test_company_guard_accepts_expected_company() -> None:
    response = b"""<ENVELOPE><BODY><DESC><STATICVARIABLES>
      <SVCURRENTCOMPANY>Sample Company FY26</SVCURRENTCOMPANY>
    </STATICVARIABLES></DESC></BODY></ENVELOPE>"""
    assert validate_company(response, "Sample Company FY26") == "Sample Company FY26"


def test_company_guard_rejects_different_company() -> None:
    response = b"""<ENVELOPE><BODY><DESC><STATICVARIABLES>
      <SVCURRENTCOMPANY>Different Company</SVCURRENTCOMPANY>
    </STATICVARIABLES></DESC></BODY></ENVELOPE>"""
    with pytest.raises(CompanyMismatch, match="does not match"):
        validate_company(response, "Sample Company FY26")


def test_company_guard_rejects_missing_company_identity() -> None:
    with pytest.raises(ValueError, match="SVCURRENTCOMPANY"):
        validate_company(b"<ENVELOPE />", "Sample Company FY26")


def test_mock_server_replays_registered_fixture() -> None:
    server = create_server("127.0.0.1", 0, FIXTURES)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        request = debtor_ledgers_request()
        with TallyClient("127.0.0.1", server.server_port, timeouts=(1, 1)) as client:
            response = client.post_xml(request)
        expected = (FIXTURES / "debtor_ledgers.xml").read_bytes()
        assert response == expected
        assert len(parse_debtor_ledgers(response)) == 3
        assert validate_company(response, "Sample Company FY26") == "Sample Company FY26"
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_mock_server_returns_tally_error_for_unregistered_request(caplog) -> None:
    server = create_server("127.0.0.1", 0, FIXTURES)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    unknown_request = (
        "<ENVELOPE><HEADER><TALLYREQUEST>Export</TALLYREQUEST>"
        "<TYPE>Collection</TYPE><ID>UnknownCollection</ID></HEADER></ENVELOPE>"
    )
    try:
        with TallyClient("127.0.0.1", server.server_port, timeouts=(1, 1)) as client:
            with pytest.raises(TallyErrorResponse, match="Unknown mock Tally request"):
                client.post_xml(unknown_request)
        assert "Unknown mock Tally request" in caplog.text
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_capture_tool_saves_private_timestamped_fixture_from_mock(tmp_path: Path) -> None:
    request_dir = tmp_path / "requests"
    output_dir = tmp_path / "private"
    request_dir.mkdir()
    (request_dir / "debtors.xml").write_text(debtor_ledgers_request(), encoding="utf-8")
    server = create_server("127.0.0.1", 0, FIXTURES)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        result = capture_to_directory(
            "127.0.0.1",
            server.server_port,
            request_dir,
            output_dir,
            timeouts=(1, 1),
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
    captures = list(output_dir.glob("debtors_*.xml"))
    assert len(captures) == 1
    assert captures[0].read_bytes() == (FIXTURES / "debtor_ledgers.xml").read_bytes()
    assert result[0]["response_size_bytes"] > 0
    assert result[0]["duration_seconds"] >= 0


def test_capture_cli_runs_end_to_end_against_mock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    request_dir = tmp_path / "requests"
    output_dir = tmp_path / "private"
    request_dir.mkdir()
    (request_dir / "debtors.xml").write_text(debtor_ledgers_request(), encoding="utf-8")
    server = create_server("127.0.0.1", 0, FIXTURES)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "capture",
                "--host",
                "127.0.0.1",
                "--port",
                str(server.server_port),
                "--requests-dir",
                str(request_dir),
                "--output-dir",
                str(output_dir),
            ],
        )
        capture_tool.main()
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
    output = capsys.readouterr().out
    assert "bytes in" in output
    assert "Saved 1 response(s)" in output
    assert len(list(output_dir.glob("debtors_*.xml"))) == 1


def test_capture_tool_prevalidates_all_requests_before_network_send(tmp_path: Path) -> None:
    request_dir = tmp_path / "requests"
    request_dir.mkdir()
    (request_dir / "a_valid.xml").write_text(debtor_ledgers_request(), encoding="utf-8")
    (request_dir / "z_invalid.xml").write_text(
        "<ENVELOPE><HEADER><TALLYREQUEST>Import</TALLYREQUEST></HEADER></ENVELOPE>",
        encoding="utf-8",
    )
    server = create_server("127.0.0.1", 0, FIXTURES)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with pytest.raises(ValueError, match="read-only"):
            capture_to_directory(
                "127.0.0.1",
                server.server_port,
                request_dir,
                tmp_path / "private",
                timeouts=(1, 1),
            )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
