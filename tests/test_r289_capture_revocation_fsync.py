"""Revocation must continue even when marker durability cannot be confirmed."""

from unittest.mock import patch

from packsphere import coordinated_capture as cc


def identity(path):
    st = path.stat()
    return st.st_dev, st.st_ino


def test_marker_file_fsync_failure_still_revokes_attestation(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("ours")
    original_fsync = cc.os.fsync
    calls = []

    def fsync_with_first_failure(fd):
        calls.append(fd)
        if len(calls) == 1:
            raise OSError("injected marker fsync failure")
        return original_fsync(fd)

    with patch.object(cc.os, "fsync", side_effect=fsync_with_first_failure):
        cc._revoke_late_completion(target, identity(target), identity(evidence))
    assert len(calls) >= 2
    assert not evidence.exists()


def test_existing_symlink_marker_does_not_block_attestation_revocation(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("ours")
    outside = tmp_path / "outside"
    outside.write_text("untouched")
    (target / ".capture-incomplete").symlink_to(outside)
    cc._revoke_late_completion(target, identity(target), identity(evidence))
    assert not evidence.exists()
    assert outside.read_text() == "untouched"
