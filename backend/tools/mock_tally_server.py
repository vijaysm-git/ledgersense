"""Serve registered synthetic Tally XML responses for adapter development."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger("mock_tally_server")
UNKNOWN_REQUEST = (
    b"<ENVELOPE><HEADER><STATUS>0</STATUS></HEADER><BODY>"
    b"<LINEERROR>Unknown mock Tally request</LINEERROR></BODY></ENVELOPE>"
)


def _load_registry(fixtures_dir: Path) -> dict[str, Path]:
    registry_path = fixtures_dir / "registry.json"
    try:
        registry_data: Any = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not load mock registry at {registry_path}.") from exc
    if not isinstance(registry_data, dict):
        raise ValueError("Mock fixture registry must be a JSON object.")
    fixtures_root = fixtures_dir.resolve()
    registry: dict[str, Path] = {}
    for request_hash, response_name in registry_data.items():
        if not isinstance(request_hash, str) or len(request_hash) != 64:
            raise ValueError("Mock registry keys must be SHA-256 hex digests.")
        if not isinstance(response_name, str) or not response_name:
            raise ValueError("Mock registry values must be response fixture paths.")
        response_path = (fixtures_dir / response_name).resolve()
        if response_path != fixtures_root and fixtures_root not in response_path.parents:
            raise ValueError("Mock response fixture must remain inside the fixture directory.")
        if not response_path.is_file():
            raise ValueError(f"Mock response fixture does not exist: {response_name}")
        registry[request_hash] = response_path
    return registry


class _MockServer(HTTPServer):
    def __init__(self, address: tuple[str, int], fixtures_dir: Path) -> None:
        self.registry = _load_registry(fixtures_dir)
        super().__init__(address, _MockHandler)


class _MockHandler(BaseHTTPRequestHandler):
    server: _MockServer

    def do_POST(self) -> None:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400, "Invalid Content-Length")
            return
        request_body = self.rfile.read(content_length)
        request_hash = hashlib.sha256(request_body).hexdigest()
        response_path = self.server.registry.get(request_hash)
        if response_path is None:
            LOGGER.warning("Unknown mock Tally request sha256=%s", request_hash)
            self.send_response(200)
            self.send_header("Content-Type", "text/xml; charset=utf-8")
            self.send_header("Content-Length", str(len(UNKNOWN_REQUEST)))
            self.end_headers()
            self.wfile.write(UNKNOWN_REQUEST)
            return
        response_body = response_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/xml; charset=utf-8")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def log_message(self, format: str, *args: object) -> None:
        LOGGER.info(format, *args)


def create_server(host: str, port: int, fixtures_dir: Path) -> HTTPServer:
    return _MockServer((host, port), fixtures_dir)


def main() -> None:
    default_fixtures = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "tally"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--fixtures-dir", type=Path, default=default_fixtures)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    server = create_server(args.host, args.port, args.fixtures_dir)
    LOGGER.info("Mock Tally listening on %s:%s", args.host, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
