from __future__ import annotations

import subprocess
import sys
from pathlib import Path


GUARD = Path(__file__).parents[1] / "tools" / "pre_commit_guard.py"


def _stage_file(repository: Path, relative_path: str, content: bytes) -> subprocess.CompletedProcess[str]:
    path = repository / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    subprocess.run(["git", "add", relative_path], cwd=repository, check=True)
    return subprocess.run(
        [sys.executable, str(GUARD)],
        cwd=repository,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def _repository(path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)


def test_pre_commit_guard_rejects_spreadsheet_outside_test_fixtures(tmp_path: Path) -> None:
    _repository(tmp_path)
    result = _stage_file(tmp_path, "sample.xlsx", b"synthetic test file")
    assert result.returncode == 1
    assert "private data file type" in result.stderr
    assert b"synthetic test file" not in result.stderr.encode()


def test_pre_commit_guard_rejects_obvious_secret_without_printing_it(tmp_path: Path) -> None:
    _repository(tmp_path)
    secret = b"LEDGERSENSE_API_TOKEN=synthetic-secret-value-that-should-not-be-shown"
    result = _stage_file(tmp_path, "config.txt", secret)
    assert result.returncode == 1
    assert "possible secret detected" in result.stderr
    assert secret.decode() not in result.stderr
