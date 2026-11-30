"""Capture verified Tally Export responses into the git-ignored private fixtures directory."""

from __future__ import annotations

import argparse
from pathlib import Path

from app.adapters.tally.capture import capture_requests
from app.adapters.tally.connector import TallyClient, TallyUnreachable


def capture_to_directory(
    host: str,
    port: int,
    request_dir: Path,
    output_dir: Path,
    *,
    timeouts: tuple[float, float] = (3.0, 60.0),
    company_name: str | None = None,
) -> list[dict]:
    request_files = sorted(request_dir.glob("*.xml"))
    if not request_files:
        raise ValueError(f"No XML request files found in {request_dir}.")
    for request_file in request_files:
        TallyClient.validate_export_request(request_file.read_bytes())
    with TallyClient(host, port, timeouts=timeouts) as client:
        return capture_requests(
            client,
            request_dir,
            output_dir,
            company_name=company_name,
        )


def main() -> None:
    default_private = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "private"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--requests-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=default_private)
    parser.add_argument("--connect-timeout", type=float, default=3.0)
    parser.add_argument("--read-timeout", type=float, default=60.0)
    parser.add_argument(
        "--company-name",
        help="Target the exact Tally company name supplied during onboarding.",
    )
    args = parser.parse_args()
    if args.connect_timeout <= 0 or args.read_timeout <= 0:
        parser.error("Timeout values must be positive.")
    try:
        manifest = capture_to_directory(
            args.host,
            args.port,
            args.requests_dir,
            args.output_dir,
            timeouts=(args.connect_timeout, args.read_timeout),
            company_name=args.company_name,
        )
    except (OSError, ValueError, TallyUnreachable) as exc:
        parser.exit(1, f"Capture failed: {exc}\n")
    for item in manifest:
        print(
            f"{item['request_name']}: {item['response_file']} "
            f"{item['response_size_bytes']} bytes in {item['duration_seconds']:.3f}s"
        )
    print(f"Saved {len(manifest)} response(s) under {args.output_dir}")


if __name__ == "__main__":
    main()
