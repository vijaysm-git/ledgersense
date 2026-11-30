from __future__ import annotations

from typing import Any

import run_server


def test_backend_binds_to_loopback_by_default(monkeypatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.delenv("LEDGERSENSE_HOST", raising=False)
    monkeypatch.setenv("LEDGERSENSE_PORT", "8123")
    monkeypatch.setattr(run_server.uvicorn, "run", lambda app, **kwargs: calls.append((app, kwargs)))

    run_server.main()

    assert calls == [("app.main:app", {"host": "127.0.0.1", "port": 8123})]
