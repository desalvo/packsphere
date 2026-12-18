"""Local capture mutex is bound to its parent directory, not a mutable path."""

import pytest
from packsphere import coordinated_capture as capture


def test_parent_rename_is_detected_on_release(tmp_path):
    parent = tmp_path / "capture-parent"
    parent.mkdir()
    with pytest.raises(capture.CaptureError, match="parent directory was replaced"):
        with capture._exclusive_capture_parent(parent):
            parent.rename(tmp_path / "original-parent")
            parent.mkdir()
    assert (tmp_path / "original-parent/.packsphere-capture.lock").is_file()
    assert not (parent / ".packsphere-capture.lock").exists()


def test_parent_symlink_swap_is_detected_without_touching_victim(tmp_path):
    parent = tmp_path / "capture-parent"
    parent.mkdir()
    victim = tmp_path / "victim"
    victim.mkdir()
    with pytest.raises(capture.CaptureError, match="parent directory was replaced"):
        with capture._exclusive_capture_parent(parent):
            parent.rename(tmp_path / "original-parent")
            parent.symlink_to(victim, target_is_directory=True)
    assert not (victim / ".packsphere-capture.lock").exists()


def test_parent_symlink_refused_on_entry(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    with pytest.raises(OSError):
        with capture._exclusive_capture_parent(alias):
            pass
    assert not (real / ".packsphere-capture.lock").exists()
