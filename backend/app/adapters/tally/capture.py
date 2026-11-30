"""Capture raw Tally responses for private fixtures and mock-server replay."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .connector import TallyClient, TallyConnectionError
from .xml_templates import debtor_ledgers_request


def capture_requests(
    client: TallyClient,
    request_dir: Path,
    output_dir: Path,
    *,
    company_name: str | None = None,
) -> list[dict]:
    request_files = sorted(request_dir.glob("*.xml"))
    if not request_files:
        raise ValueError(
            f"No XML request files found in {request_dir}. "
            "Only add request XML captured or verified against the target Tally version."
        )
    request_bodies = []
    for request_file in request_files:
        request_body = request_file.read_bytes()
        if company_name is not None:
            if request_body.decode("utf-8") != debtor_ledgers_request():
                raise ValueError(
                    "--company-name can only be used with the verified DebtorLedgers request."
                )
            request_body = debtor_ledgers_request(company_name).encode("utf-8")
        request_bodies.append(
            (request_file, TallyClient.validate_export_request(request_body))
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    run_timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    manifest: list[dict] = []
    for request_file, request_body in request_bodies:
        captured_at = datetime.now(timezone.utc)
        timestamp = captured_at.strftime("%Y%m%dT%H%M%S%fZ")
        started = time.perf_counter()
        response_body = client.post_xml(request_body)
        duration_seconds = time.perf_counter() - started
        response_name = f"{request_file.stem}_{timestamp}.xml"
        response_path = output_dir / response_name
        response_path.write_bytes(response_body)
        manifest.append({
            "request_name": request_file.stem,
            "request_sha256": hashlib.sha256(request_body).hexdigest(),
            "response_file": response_name,
            "response_sha256": hashlib.sha256(response_body).hexdigest(),
            "response_size_bytes": len(response_body),
            "duration_seconds": round(duration_seconds, 6),
            "http_status": 200,
            "captured_at": captured_at.isoformat(),
            "target_company": company_name.strip() if company_name is not None else None,
        })

    manifest_path = output_dir / f"manifest_{run_timestamp}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def _safe_endpoint(value: str) -> str:
    if not value.startswith("http://"):
        raise argparse.ArgumentTypeError("Tally endpoint must use http://.")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture raw responses from Tally's HTTP/XML server.")
    parser.add_argument("--endpoint", type=_safe_endpoint, default="http://127.0.0.1:9000")
    parser.add_argument("--requests-dir", type=Path, required=True, help="Directory of verified *.xml request files.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Private, untracked response output directory.")
    parser.add_argument(
        "--company-name",
        help="Target the exact Tally company name supplied during onboarding.",
    )
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()

    if args.timeout <= 0:
        parser.error("--timeout must be positive.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    endpoint = urlsplit(args.endpoint)
    if not endpoint.hostname:
        parser.error("--endpoint must include a hostname.")
    with TallyClient(
        endpoint.hostname,
        endpoint.port or 9000,
        timeouts=(args.timeout, args.timeout),
    ) as client:
        try:
            manifest = capture_requests(
                client,
                args.requests_dir,
                args.output_dir,
                company_name=args.company_name,
            )
        except TallyConnectionError as exc:
            parser.exit(1, f"Capture failed: {exc}\n")
        except (OSError, ValueError) as exc:
            parser.exit(1, f"Capture failed: {exc}\n")
    print(f"Captured {len(manifest)} response(s) in {args.output_dir}")


if __name__ == "__main__":
    main()
