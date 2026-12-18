import io
import tarfile
import pytest
from packsphere.artifact_snapshot import create_snapshot, verify_snapshot, restore_snapshot


def test_round_trip(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "tenant").mkdir()
    (source / "tenant" / "data.bin").write_bytes(b"abc" * 20)
    archive = tmp_path / "archive.tar"
    result = create_snapshot(source, archive)
    assert result["files"] == 1
    assert verify_snapshot(archive)["bytes"] == 60
    restored = tmp_path / "restored"
    assert restore_snapshot(archive, restored)["restored"]
    assert (restored / "tenant/data.bin").read_bytes() == b"abc" * 20
    with pytest.raises(FileExistsError):
        restore_snapshot(archive, restored)


def test_reject_symlinks(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    (root / "link").symlink_to("/etc/passwd")
    with pytest.raises(ValueError):
        create_snapshot(root, tmp_path / "bundle.tar")


def test_reject_corrupted_data(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a").write_bytes(b"true")
    archive = tmp_path / "bundle.tar"
    create_snapshot(source, archive)
    with tarfile.open(archive, "a") as tar:
        info = tarfile.TarInfo("bad")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"a"))
    with pytest.raises(ValueError):
        verify_snapshot(archive)
    with pytest.raises(ValueError):
        restore_snapshot(archive, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()
