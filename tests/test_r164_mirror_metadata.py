import pytest
from packsphere.mirror_reconcile import _read_regular, _json_metadata
from packsphere.mirror import MirrorError


def test_reject_symlink(tmp_path):
    original = tmp_path / "data"
    original.write_text("secret")
    link = tmp_path / "state.json"
    link.symlink_to(original)
    with pytest.raises(MirrorError):
        _read_regular(link)


def test_reject_non_regular(tmp_path):
    with pytest.raises(MirrorError):
        _read_regular(tmp_path)


def test_reject_oversized_metadata(tmp_path):
    f = tmp_path / "huge"
    f.write_bytes(b"x" * 1025)
    with pytest.raises(MirrorError):
        _read_regular(f, max_bytes=1024)


def test_absent_optional(tmp_path):
    assert _read_regular(tmp_path / "missing", required=False) is None


def test_reject_invalid_json(tmp_path):
    f = tmp_path / "bad.json"
    f.write_bytes(b"{invalid")
    with pytest.raises(MirrorError):
        _json_metadata(f)
