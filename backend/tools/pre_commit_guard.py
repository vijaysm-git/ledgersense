from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath


FORBIDDEN_EXTENSIONS = {".xml", ".xlsx", ".xlsm", ".csv"}
SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"(?i)SUPABASE_SERVICE_ROLE_KEY\s*=\s*['\"]?(?!\s*(?:\$\{|<|your_|changeme|example))[A-Za-z0-9._-]{20,}"),
    re.compile(rb"(?i)LEDGERSENSE_API_TOKEN\s*=\s*['\"]?(?!\s*(?:\$\{|<|your_|changeme|example))[A-Za-z0-9._-]{32,}"),
    re.compile(rb"(?i)(?:DB_PASSWORD|API_KEY|SECRET_KEY)\s*=\s*['\"]?(?!\s*(?:\$\{|<|your_|changeme|example))[^'\"\s]{8,}"),
    re.compile(rb"(?i)(?:DATABASE_URL|SUPABASE_URL)\s*=\s*['\"]?postgres(?:ql)?://[^'\"\s]{12,}"),
    re.compile(rb"\bsk_(?:live|test)_[A-Za-z0-9]{16,}\b"),
)


def _staged_paths() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
        check=True,
        stdout=subprocess.PIPE,
    )
    return [path.decode("utf-8", errors="surrogateescape") for path in result.stdout.split(b"\0") if path]


def _staged_content(path: str) -> bytes:
    result = subprocess.run(
        ["git", "show", f":{path}"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    return result.stdout


def main() -> int:
    try:
        paths = _staged_paths()
        failures: list[str] = []
        for path in paths:
            candidate = PurePosixPath(path)
            if candidate.suffix.lower() in FORBIDDEN_EXTENSIONS and not (
                "tests" in candidate.parts and "fixtures" in candidate.parts
            ):
                failures.append(f"{path}: private data file type is not allowed outside tests/fixtures")
                continue
            content = _staged_content(path)
            if any(pattern.search(content) for pattern in SECRET_PATTERNS):
                failures.append(f"{path}: possible secret detected")

        if failures:
            for failure in failures:
                print(f"BLOCKED: {failure}", file=sys.stderr)
            return 1
        return 0
    except subprocess.CalledProcessError:
        print("BLOCKED: unable to inspect staged files", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
