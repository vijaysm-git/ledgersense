"""Completeness checks for checksummed, multi-part snapshot packages."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable


class SnapshotIncompleteError(ValueError):
    """Raised when a declared snapshot part is missing or fails its checksum."""


@dataclass(frozen=True)
class SnapshotPart:
    file_name: str
    sha256: str


def verify_snapshot_parts(root: Path, parts: Iterable[SnapshotPart]) -> dict[str, bytes]:
    declared = list(parts)
    if not declared:
        raise SnapshotIncompleteError("Snapshot has no declared parts.")

    root_path = root.resolve()
    verified: dict[str, bytes] = {}
    for part in declared:
        relative = PurePosixPath(part.file_name)
        if (
            not part.file_name
            or relative.is_absolute()
            or any(piece in {"", ".", ".."} for piece in relative.parts)
        ):
            raise ValueError("Snapshot part names must be safe relative paths.")
        if part.file_name in verified:
            raise ValueError("Snapshot part names must be unique.")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", part.sha256):
            raise ValueError("Snapshot part SHA-256 must contain exactly 64 hexadecimal characters.")

        target = root_path.joinpath(*relative.parts).resolve()
        if target != root_path and root_path not in target.parents:
            raise ValueError("Snapshot part path must remain inside the snapshot directory.")
        try:
            content = target.read_bytes()
        except FileNotFoundError as exc:
            raise SnapshotIncompleteError("A declared snapshot part is missing.") from exc
        if hashlib.sha256(content).hexdigest() != part.sha256.lower():
            raise SnapshotIncompleteError("A declared snapshot part failed its SHA-256 check.")
        verified[part.file_name] = content
    return verified
