"""Revocation is independent of marker creation and inspection failures."""

import os
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cc


def identity(path):
    st = path.stat()
    return st.st_dev, st.st_ino


@pytest.mark.parametrize("operation", ["stat", "open", "write", "fsync"])
def test_marker_io_failure_cannot_preserve_attestation(tmp_path, operation):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("owned")
    directory_identity, evidence_identity = identity(target), identity(evidence)
    original = getattr(cc.os, operation)

    def failing(*args, **kwargs):
        if operation == "stat" and args[0] == ".capture-incomplete":
            raise PermissionError("marker stat denied")
        if operation == "open" and args[0] == ".capture-incomplete":
            raise PermissionError("marker create denied")
        if operation in ("write", "fsync"):
            if operation == "write" or (target / ".capture-incomplete").exists():
                raise OSError("marker write/fsync failed")
        return original(*args, **kwargs)

    with patch.object(cc.os, operation, side_effect=failing):
        cc._revoke_late_completion(target, directory_identity, evidence_identity)
    assert not evidence.exists()
