"""ASGI entry point retained for the documented ``uvicorn app.main:app`` command."""

from .api.routes import app

__all__ = ["app"]
