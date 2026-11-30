from __future__ import annotations

import os

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from app import security
from app.storage import db


def _validate_test_url(name: str, url: str) -> dict[str, str]:
    if os.environ.get("LEDGERSENSE_TEST_DATABASE_CONFIRM") != "synthetic-local-only":
        pytest.fail("RLS integration requires LEDGERSENSE_TEST_DATABASE_CONFIRM=synthetic-local-only.")
    details = conninfo_to_dict(url)
    if details.get("host") not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail(f"{name} must point to a local disposable PostgreSQL instance.")
    if not details.get("dbname", "").startswith("ledgersense_test"):
        pytest.fail(f"{name} database name must start with 'ledgersense_test'.")
    if not details.get("user"):
        pytest.fail(f"{name} must include an explicit PostgreSQL role.")
    return details


def test_test_database_guard_requires_explicit_synthetic_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("LEDGERSENSE_TEST_DATABASE_CONFIRM", raising=False)

    with pytest.raises(pytest.fail.Exception, match="synthetic-local-only"):
        _validate_test_url(
            "LEDGERSENSE_TEST_DATABASE_URL",
            "postgresql://test@127.0.0.1/ledgersense_test_guard",
        )


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://test@db.example/ledgersense_test_guard",
        "postgresql://test@127.0.0.1/customer_database",
    ],
)
def test_test_database_guard_rejects_non_local_or_non_test_database(
    monkeypatch: pytest.MonkeyPatch,
    url: str,
) -> None:
    monkeypatch.setenv("LEDGERSENSE_TEST_DATABASE_CONFIRM", "synthetic-local-only")

    with pytest.raises(pytest.fail.Exception):
        _validate_test_url("LEDGERSENSE_TEST_DATABASE_URL", url)


def test_postgres_rls_isolates_tenants_for_non_privileged_role(monkeypatch: pytest.MonkeyPatch) -> None:
    app_url = os.environ.get("LEDGERSENSE_TEST_DATABASE_URL")
    admin_url = os.environ.get("LEDGERSENSE_TEST_DATABASE_ADMIN_URL")
    if not app_url or not admin_url:
        pytest.skip("Set both local synthetic-only PostgreSQL test URLs to enable RLS integration.")

    app_details = _validate_test_url("LEDGERSENSE_TEST_DATABASE_URL", app_url)
    admin_details = _validate_test_url("LEDGERSENSE_TEST_DATABASE_ADMIN_URL", admin_url)
    if app_details["dbname"] != admin_details["dbname"]:
        pytest.fail("The test and bootstrap URLs must target the same disposable database.")
    if app_details["user"] == admin_details["user"]:
        pytest.fail("Use a separate non-privileged app role and bootstrap role.")

    with psycopg.connect(app_url) as connection:
        role = connection.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"
        ).fetchone()
    assert role == (False, False), "Application test role must not bypass row-level security."

    monkeypatch.setenv("SUPABASE_SSLMODE", "disable")
    monkeypatch.setattr(db, "DATABASE_URL", admin_url)
    with security.request_identity("sai", "rls-integration-test"):
        db.init_db()

    with psycopg.connect(admin_url, autocommit=True) as connection:
        app_role = sql.Identifier(app_details["user"])
        connection.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(app_role)
        )
        connection.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(
                app_role
            )
        )
        connection.execute(
            sql.SQL("GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                app_role
            )
        )

    with security.request_identity("sai", "rls-integration-test"):
        db.save_snapshot("synthetic-sai-row", [])

    monkeypatch.setattr(db, "DATABASE_URL", app_url)
    with security.request_identity("sai", "rls-integration-test"):
        with db._connect() as connection:
            rows = connection.execute("SELECT source_name FROM snapshots").fetchall()
    assert rows == [{"source_name": "synthetic-sai-row"}]

    with security.request_identity("synthetic-other-tenant", "rls-integration-test"):
        with db._connect() as connection:
            rows = connection.execute("SELECT source_name FROM snapshots").fetchall()
        assert rows == []

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with db._connect() as connection:
                connection.execute(
                    """INSERT INTO snapshots (created_at, source_name, rows_json, tenant_id)
                       VALUES (now(), 'synthetic-cross-tenant-write', '[]'::jsonb, 'sai')"""
                )
