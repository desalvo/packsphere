"""Regression for durable, safe incomplete capture markers."""

from packsphere.coordinated_capture import _revoke_late_completion


def identity(path):
    st = path.stat()
    return st.st_dev, st.st_ino


def test_marker_is_newline_terminated(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("attestation")
    _revoke_late_completion(target, identity(target), identity(evidence))
    assert (target / ".capture-incomplete").read_bytes() == b"PackSphere incomplete coordinated capture\n"
    assert not evidence.exists()


def test_symlink_marker_cannot_block_attestation_revocation(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    evidence = target / "recovery-set.json"
    evidence.write_text("attestation")
    outside = tmp_path / "outside"
    outside.write_text("untouched")
    (target / ".capture-incomplete").symlink_to(outside)
    _revoke_late_completion(target, identity(target), identity(evidence))
    assert not evidence.exists()
    assert outside.read_text() == "untouched"
