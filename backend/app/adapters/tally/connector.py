
"""Read-only, serialized transport for Tally's HTTP/XML interface."""

from __future__ import annotations

import threading
import time
from xml.etree import ElementTree

import requests
from urllib3.exceptions import ReadTimeoutError

from .decode import decode_tally_response

_REQUEST_LOCK = threading.Lock()


class TallyUnreachable(RuntimeError):
    """Raised when the Tally HTTP server cannot be reached."""


class TallyTimeout(TallyUnreachable):
    """Raised when Tally does not respond within the configured timeout."""


class TallyErrorResponse(ValueError):
    """Raised when Tally returns an HTTP or application-level error."""


# Kept as an import-compatible name for the existing capture command.
TallyConnectionError = TallyUnreachable
TallyResponseError = TallyErrorResponse


class TallyClient:
    """Send Export requests to one Tally server, never concurrently."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 9000,
        timeouts: tuple[float, float] = (3.0, 60.0),
        *,
        max_attempts: int = 3,
        backoff_seconds: float = 0.25,
        session: requests.Session | None = None,
        sleeper=time.sleep,
    ) -> None:
        if not host or "://" in host or "/" in host:
            raise ValueError("Tally host must be a hostname or IP address without a scheme.")
        if not 1 <= port <= 65535:
            raise ValueError("Tally port must be between 1 and 65535.")
        if len(timeouts) != 2 or any(timeout <= 0 for timeout in timeouts):
            raise ValueError("Tally timeouts must be positive (connect, read) seconds.")
        if max_attempts < 1:
            raise ValueError("Tally max_attempts must be at least 1.")
        if backoff_seconds < 0:
            raise ValueError("Tally backoff_seconds cannot be negative.")
        self.host = host
        self.port = port
        self.endpoint = f"http://{host}:{port}"
        self.timeouts = timeouts
        self.max_attempts = max_attempts
        self.backoff_seconds = backoff_seconds
        self._session = session or requests.Session()
        self._sleeper = sleeper

    @staticmethod
    def _validate_export_request(xml_request: bytes | str) -> bytes:
        body = xml_request.encode("utf-8") if isinstance(xml_request, str) else xml_request
        if not isinstance(body, bytes) or not body.strip():
            raise ValueError("Tally XML request must be non-empty bytes or text.")
        try:
            root = ElementTree.fromstring(body)
        except ElementTree.ParseError as exc:
            raise ValueError("Tally request must be well-formed XML.") from exc
        request_type = root.findtext("./HEADER/TALLYREQUEST")
        if request_type != "Export":
            raise ValueError("Tally adapter is read-only: only TALLYREQUEST=Export is allowed.")
        return body

    validate_export_request = _validate_export_request

    @staticmethod
    def _is_timeout_error(error: BaseException) -> bool:
        pending: list[BaseException] = [error]
        seen: set[int] = set()
        while pending:
            current = pending.pop()
            if id(current) in seen:
                continue
            seen.add(id(current))
            if isinstance(current, (requests.Timeout, TimeoutError, ReadTimeoutError)):
                return True
            if current.__cause__ is not None:
                pending.append(current.__cause__)
            if current.__context__ is not None:
                pending.append(current.__context__)
            pending.extend(argument for argument in current.args if isinstance(argument, BaseException))
        return False

    @staticmethod
    def _raise_for_tally_error(body: bytes) -> None:
        try:
            root = ElementTree.fromstring(decode_tally_response(body))
        except (ElementTree.ParseError, UnicodeError) as exc:
            raise TallyErrorResponse("Tally returned malformed XML.") from exc
        status = root.findtext("./HEADER/STATUS")
        line_errors = [
            (element.text or "").strip()
            for element in root.findall(".//LINEERROR")
            if (element.text or "").strip()
        ]
        if status != "1" or line_errors:
            details = "; ".join(line_errors) or f"STATUS was {status!r}"
            raise TallyErrorResponse(f"Tally rejected the request: {details}")

    def post_xml(self, xml_request: bytes | str) -> bytes:
        body = self._validate_export_request(xml_request)
        with _REQUEST_LOCK:
            last_error: Exception | None = None
            for attempt in range(self.max_attempts):
                try:
                    response = self._session.post(
                        self.endpoint,
                        data=body,
                        headers={"Content-Type": "text/xml"},
                        timeout=self.timeouts,
                    )
                except requests.Timeout as exc:
                    last_error = TallyTimeout(
                        f"Tally did not respond within connect/read timeouts "
                        f"{self.timeouts!r} at {self.endpoint}."
                    )
                    last_error.__cause__ = exc
                except requests.ConnectionError as exc:
                    if self._is_timeout_error(exc):
                        last_error = TallyTimeout(
                            f"Tally did not respond within connect/read timeouts "
                            f"{self.timeouts!r} at {self.endpoint}."
                        )
                    else:
                        last_error = TallyUnreachable(f"Could not reach Tally at {self.endpoint}.")
                    last_error.__cause__ = exc
                except requests.RequestException as exc:
                    last_error = TallyUnreachable(f"Tally request failed at {self.endpoint}.")
                    last_error.__cause__ = exc
                else:
                    if response.status_code >= 500:
                        last_error = TallyUnreachable(
                            f"Tally returned HTTP {response.status_code}."
                        )
                        if attempt + 1 == self.max_attempts:
                            raise last_error
                    elif not 200 <= response.status_code < 300:
                        raise TallyErrorResponse(f"Tally returned HTTP {response.status_code}.")
                    else:
                        self._raise_for_tally_error(response.content)
                        return response.content

                if attempt + 1 < self.max_attempts:
                    self._sleeper(self.backoff_seconds * (2**attempt))

            assert last_error is not None
            raise last_error

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> "TallyClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
