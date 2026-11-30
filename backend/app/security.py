from __future__ import annotations

import os
from contextvars import ContextVar, Token
from contextlib import contextmanager
from typing import Iterator


_tenant_id: ContextVar[str | None] = ContextVar("ledgersense_tenant_id", default=None)
_token_id: ContextVar[str] = ContextVar("ledgersense_token_id", default="unknown")


def current_tenant_id() -> str:
    return _tenant_id.get() or os.environ.get("LEDGERSENSE_TENANT_ID", "sai")


def current_token_id() -> str:
    return _token_id.get()


@contextmanager
def request_identity(tenant_id: str, token_id: str) -> Iterator[None]:
    tenant_token: Token[str] = _tenant_id.set(tenant_id)
    auth_token: Token[str] = _token_id.set(token_id)
    try:
        yield
    finally:
        _tenant_id.reset(tenant_token)
        _token_id.reset(auth_token)
