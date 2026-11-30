import hashlib

import pytest

from app.core.snapshot_parts import (
    SnapshotIncompleteError,
    SnapshotPart,
    verify_snapshot_parts,
)


def test_snapshot_parts_are_verified_by_sha256(tmp_path):
    content = b'{"rows":[]}'
    (tmp_path / "part.json").write_bytes(content)

    assert verify_snapshot_parts(
        tmp_path, [SnapshotPart("part.json", hashlib.sha256(content).hexdigest())]
    ) == {"part.json": content}


def test_missing_snapshot_part_blocks_completeness(tmp_path):
    with pytest.raises(SnapshotIncompleteError, match="missing"):
        verify_snapshot_parts(tmp_path, [SnapshotPart("missing.json", "0" * 64)])


def test_snapshot_part_checksum_mismatch_blocks_completeness(tmp_path):
    (tmp_path / "part.json").write_bytes(b"synthetic data")

    with pytest.raises(SnapshotIncompleteError, match="SHA-256"):
        verify_snapshot_parts(tmp_path, [SnapshotPart("part.json", "0" * 64)])


@pytest.mark.parametrize("name", ["../outside.json", "/outside.json", "sub/../../outside.json"])
def test_snapshot_part_rejects_paths_outside_package(tmp_path, name):
    with pytest.raises(ValueError, match="relative paths"):
        verify_snapshot_parts(tmp_path, [SnapshotPart(name, "0" * 64)])
