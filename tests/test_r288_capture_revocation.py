"""A hostile or racing marker must not leave a failed capture attested."""

import os
from unittest.mock import patch
from packsphere import coordinated_capture as cc


def identity(path):
    st = path.stat()
    return st.st_dev, st.st_ino


def test_hardlinked_marker_does_not_block_attestation_revocation(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("ours")
    outside = tmp_path / "outside"
    outside.write_text("preserve")
    os.link(outside, target / ".capture-incomplete")
    cc._revoke_late_completion(target, identity(target), identity(evidence))
    assert not evidence.exists()
    assert outside.read_text() == "preserve"
    assert (target / ".capture-incomplete").exists()


def test_racing_marker_creation_does_not_block_revocation(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("ours")
    original_open = cc.os.open

    def raced_open(path, flags, *args, **kwargs):
        if path == ".capture-incomplete":
            (target / ".capture-incomplete").write_text("foreign marker")
            raise FileExistsError(path)
        return original_open(path, flags, *args, **kwargs)

    with patch.object(cc.os, "open", side_effect=raced_open):
        cc._revoke_late_completion(target, identity(target), identity(evidence))
    assert not evidence.exists()
    assert (target / ".capture-incomplete").read_text() == "foreign marker"
