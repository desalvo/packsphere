from pathlib import Path
import pytest
from packsphere import repositories as r


def test_signed_package_required(tmp_path, monkeypatch):
    folder = tmp_path / "generation"
    (folder / "Packages").mkdir(parents=True)
    (folder / "Packages" / "one.rpm").write_bytes(b"fixture")
    monkeypatch.setattr(r, "_run", lambda *a, **kw: "Header SHA256 digest: OK")
    with pytest.raises(r.PublishError, match="signature"):
        r.verify_rpm_package_signatures(folder)


def test_signed_package_ok(tmp_path, monkeypatch):
    folder = tmp_path / "generation"
    (folder / "Packages").mkdir(parents=True)
    (folder / "Packages" / "one.rpm").write_bytes(b"fixture")
    monkeypatch.setattr(r, "_run", lambda *a, **kw: "Header V4 RSA/SHA256 Signature, key ID 12345678: OK")
    assert r.verify_rpm_package_signatures(folder)["verified_packages"] == 1


def test_missing_key_fails(tmp_path, monkeypatch):
    folder = tmp_path / "generation"
    (folder / "Packages").mkdir(parents=True)
    (folder / "Packages" / "one.rpm").write_bytes(b"fixture")
    monkeypatch.setattr(r, "_run", lambda *a, **kw: "Header V4 RSA/SHA256 Signature, key ID 12345678: NOKEY")
    with pytest.raises(r.PublishError):
        r.verify_rpm_package_signatures(folder)


def test_empty_repo_fails(tmp_path):
    (tmp_path / "Packages").mkdir()
    with pytest.raises(r.PublishError):
        r.verify_rpm_package_signatures(tmp_path)


def test_symlink_fails(tmp_path):
    (tmp_path / "Packages").mkdir()
    (tmp_path / "Packages" / "one.rpm").symlink_to(tmp_path / "target")
    with pytest.raises(r.PublishError):
        r.verify_rpm_package_signatures(tmp_path)
