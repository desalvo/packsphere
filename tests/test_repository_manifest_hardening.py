import hashlib
import pytest
from packsphere.repositories import verify_generation, PublishError


def make(tmp_path):
    generation = "a" * 32
    folder = tmp_path / "generations" / generation
    folder.mkdir(parents=True)
    (folder / "payload.deb").write_bytes(b"package")
    h = hashlib.sha256(b"package").hexdigest()
    (folder / "SHA256SUMS").write_text(f"{h}  payload.deb\n")
    return generation, folder


def test_complete_manifest(tmp_path):
    gen, folder = make(tmp_path)
    assert verify_generation(tmp_path, gen)["verified_files"] == 1
    (folder / "unexpected.txt").write_text("rogue")
    with pytest.raises(PublishError, match="Untracked"):
        verify_generation(tmp_path, gen)


def test_manifest_duplicate_and_traversal(tmp_path):
    gen, folder = make(tmp_path)
    original = (folder / "SHA256SUMS").read_text()
    (folder / "SHA256SUMS").write_text(original * 2)
    with pytest.raises(PublishError, match="Duplicate"):
        verify_generation(tmp_path, gen)
    (folder / "SHA256SUMS").write_text("0" * 64 + "  ../escape\n")
    with pytest.raises(PublishError, match="Unsafe"):
        verify_generation(tmp_path, gen)


def test_symlink_and_missing(tmp_path):
    gen, folder = make(tmp_path)
    (folder / "link").symlink_to(folder / "payload.deb")
    with pytest.raises(PublishError, match="symlinks"):
        verify_generation(tmp_path, gen)
    (folder / "link").unlink()
    (folder / "payload.deb").unlink()
    with pytest.raises(PublishError, match="Missing"):
        verify_generation(tmp_path, gen)
