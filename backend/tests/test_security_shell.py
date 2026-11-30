from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import security
from app.api import routes
from app.storage import db


TOKEN = "test-only-shared-secret-with-32-characters"


@pytest.fixture
def api_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LEDGERSENSE_API_TOKEN", TOKEN)
    monkeypatch.setenv("LEDGERSENSE_API_TOKEN_ID", "test-token")
    monkeypatch.setenv("LEDGERSENSE_TENANT_ID", "sai")
    monkeypatch.setenv("SUPABASE_URL", "postgresql://test.invalid/db")
    monkeypatch.setattr(routes, "init_db", lambda: None)
    with TestClient(routes.app) as client:
        yield client


def test_health_is_the_only_unauthenticated_api_route(api_client: TestClient) -> None:
    assert api_client.get("/api/health").status_code == 200
    for response in (
        api_client.get("/api/dashboard"),
        api_client.get("/api/stock/dashboard"),
        api_client.post("/api/import"),
        api_client.post("/api/tally/preview"),
    ):
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required."}


def test_valid_bearer_token_is_accepted(api_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(routes, "_dashboard", lambda: {"snapshot": None, "analysis": None, "history": []})
    response = api_client.get("/api/dashboard", headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 200
    assert response.json()["snapshot"] is None


def test_tally_preview_requires_connection_configuration(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("LEDGERSENSE_TALLY_HOST", raising=False)
    monkeypatch.delenv("LEDGERSENSE_TALLY_COMPANY", raising=False)
    response = api_client.post("/api/tally/preview", headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 503
    assert "LEDGERSENSE_TALLY_HOST" in response.json()["detail"]


def test_tally_preview_is_company_guarded_and_does_not_save_snapshot(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture = Path(__file__).parent / "fixtures" / "tally" / "debtor_ledgers.xml"
    request_xmls: list[str] = []

    class FakeTallyClient:
        def __init__(self, host: str, port: int, *, max_attempts: int) -> None:
            assert (host, port, max_attempts) == ("127.0.0.1", 9000, 1)

        def __enter__(self) -> "FakeTallyClient":
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def post_xml(self, request_xml: str) -> bytes:
            request_xmls.append(request_xml)
            return fixture.read_bytes()

    monkeypatch.setenv("LEDGERSENSE_TALLY_HOST", "127.0.0.1")
    monkeypatch.setenv("LEDGERSENSE_TALLY_COMPANY", "Sample Company FY26")
    monkeypatch.setattr(routes, "TallyClient", FakeTallyClient)
    monkeypatch.setattr(
        routes,
        "save_snapshot",
        lambda *_args, **_kwargs: pytest.fail("preview must not save a snapshot"),
    )
    response = api_client.post("/api/tally/preview", headers={"Authorization": f"Bearer {TOKEN}"})

    assert response.status_code == 200
    assert response.json() == {
        "status": "preview_only",
        "company": "Sample Company FY26",
        "ledger_count": 3,
        "snapshot_saved": False,
        "ageing_available": False,
    }
    assert len(request_xmls) == 1
    assert "SVCURRENTCOMPANY" in request_xmls[0]
    assert "Customer One" not in response.text


def test_tally_preview_blocks_response_without_company_identity(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeTallyClient:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            pass

        def __enter__(self) -> "FakeTallyClient":
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def post_xml(self, _request_xml: str) -> bytes:
            return b"<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER></ENVELOPE>"

    monkeypatch.setenv("LEDGERSENSE_TALLY_HOST", "127.0.0.1")
    monkeypatch.setenv("LEDGERSENSE_TALLY_COMPANY", "Sample Company FY26")
    monkeypatch.setattr(routes, "TallyClient", FakeTallyClient)
    response = api_client.post("/api/tally/preview", headers={"Authorization": f"Bearer {TOKEN}"})

    assert response.status_code == 409
    assert "preview was blocked" in response.json()["detail"]


def test_unmapped_tenant_request_cannot_read_pilot_data(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeConnection:
        query = ""
        params: tuple[object, ...] = ()

        def __enter__(self) -> "FakeConnection":
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def execute(self, query: str, params: tuple[object, ...]) -> "FakeConnection":
            self.query = query
            self.params = params
            return self

        def fetchone(self) -> None:
            return None

    connection = FakeConnection()
    monkeypatch.setattr(db, "_connect", lambda: connection)
    response = api_client.get(
        "/api/dashboard",
        headers={"Authorization": f"Bearer {TOKEN}", "X-Tenant-ID": "another-tenant"},
    )
    assert response.status_code == 200
    assert response.json() == {"snapshot": None, "analysis": None, "history": []}
    assert "WHERE tenant_id = %s" in connection.query
    assert connection.params == ("__unmapped__",)


def test_startup_rejects_missing_or_short_api_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "postgresql://test.invalid/db")
    monkeypatch.delenv("LEDGERSENSE_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="LEDGERSENSE_API_TOKEN"):
        routes.validate_startup_configuration()
    monkeypatch.setenv("LEDGERSENSE_API_TOKEN", "too-short")
    with pytest.raises(RuntimeError, match="at least 32 characters"):
        routes.validate_startup_configuration()


def test_startup_rejects_missing_database_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LEDGERSENSE_API_TOKEN", TOKEN)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="SUPABASE_URL or DATABASE_URL"):
        routes.validate_startup_configuration()


def test_tenant_migration_enforces_rls_for_every_business_table() -> None:
    migration = (Path(__file__).parents[1] / "migrations" / "001_tenant_isolation.sql").read_text()
    tables = (
        "snapshots",
        "ledger_groups",
        "financial_report_snapshots",
        "financial_ratio_thresholds",
        "stock_import_batches",
        "stock_movements",
        "stock_settings",
        "stock_ageing_batches",
        "stock_ageing_items",
        "import_audit_log",
    )
    for table in tables:
        assert f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'sai'" in migration or (
            table == "import_audit_log" and "tenant_id TEXT NOT NULL DEFAULT 'sai'" in migration
        )
        assert f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY" in migration


def test_database_connection_sets_active_tenant_for_rls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeConnection:
        query = ""
        params: tuple[object, ...] = ()
        closed = False

        def execute(self, query: str, params: tuple[object, ...]) -> None:
            self.query = query
            self.params = params

        def close(self) -> None:
            self.closed = True

    connection = FakeConnection()
    monkeypatch.setattr(db, "DATABASE_URL", "postgresql://test.invalid/db")
    monkeypatch.setattr(db.psycopg, "connect", lambda *_args, **_kwargs: connection)
    with security.request_identity("__unmapped__", "test-token"):
        assert db._connect() is connection
    assert "set_config('ledgersense.tenant_id'" in connection.query
    assert connection.params == ("__unmapped__",)


def test_import_audit_record_contains_metadata_only(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeConnection:
        query = ""
        params: tuple[object, ...] = ()

        def __enter__(self) -> "FakeConnection":
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def execute(self, query: str, params: tuple[object, ...]) -> None:
            self.query = query
            self.params = params

    connection = FakeConnection()
    monkeypatch.setattr(db, "_connect", lambda: connection)
    with security.request_identity("sai", "test-token"):
        db.record_import_audit("receivables.import", "192.0.2.10", "report.xlsx", 3)
    assert connection.params[:3] == ("sai", "test-token", "receivables.import")
    assert connection.params[4:] == ("192.0.2.10", "report.xlsx", 3)
    assert "rows_json" not in connection.query
    assert "balance" not in connection.query.lower()


def test_authenticated_receivables_import_records_audit_metadata(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit: list[tuple[object, ...]] = []
    monkeypatch.setattr(routes, "parse_upload", lambda *_: [object(), object()])
    monkeypatch.setattr(routes, "save_snapshot", lambda filename, _rows: {"id": 1, "source_name": filename})
    monkeypatch.setattr(routes, "_dashboard", lambda: {"snapshot": None, "analysis": None, "history": []})
    monkeypatch.setattr(routes, "record_import_audit", lambda *args: audit.append(args))

    response = api_client.post(
        "/api/import",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files={"file": ("synthetic.csv", b"synthetic fixture only", "text/csv")},
    )

    assert response.status_code == 200
    assert audit == [("receivables.import", "unknown", "synthetic.csv", 2)]
