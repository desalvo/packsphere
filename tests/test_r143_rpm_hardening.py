from pathlib import Path
import pytest
from packsphere import repositories as repo
from packsphere.signing_policy import SigningPolicy

KEY = "A" * 40


def test_packages_directory_symlink_rejected(tmp_path):
    outside = tmp_path / "external"
    outside.mkdir()
    (tmp_path / "Packages").symlink_to(outside, target_is_directory=True)
    with pytest.raises(repo.PublishError, match="Unsafe RPM Packages"):
        repo.verify_rpm_package_signatures(tmp_path)


def test_key_directory_writable_by_others_rejected(monkeypatch, tmp_path):
    directory = tmp_path / "keys"
    directory.mkdir(mode=0o777)
    directory.chmod(0o777)
    (directory / "trusted.asc").write_text("key")
    monkeypatch.setenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", str(directory))
    with pytest.raises(repo.PublishError, match="writable"):
        with repo._isolated_rpm_trust(SigningPolicy(frozenset({KEY}))):
            pass


def test_key_file_writable_by_group_rejected(monkeypatch, tmp_path):
    directory = tmp_path / "keys"
    directory.mkdir()
    key = directory / "trusted.asc"
    key.write_text("key")
    key.chmod(0o664)
    monkeypatch.setenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", str(directory))
    with pytest.raises(repo.PublishError, match="Unsafe RPM trusted"):
        with repo._isolated_rpm_trust(SigningPolicy(frozenset({KEY}))):
            pass


def test_package_mutation_during_verification_rejected(monkeypatch, tmp_path):
    packages = tmp_path / "Packages"
    packages.mkdir()
    package = packages / "example.rpm"
    package.write_bytes(b"start")

    def fake_run(args, cwd=None):
        package.write_bytes(b"changed content")
        return "Header V4 RSA/SHA256 Signature, key ID 12345678: OK"

    monkeypatch.setattr(repo, "_run", fake_run)
    with pytest.raises(repo.PublishError, match="changed during verification"):
        repo.verify_rpm_package_signatures(tmp_path)
