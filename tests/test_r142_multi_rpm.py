import pytest
from packsphere import repositories as repo


def test_verifies_each_rpm_not_just_last(tmp_path, monkeypatch):
    packages = tmp_path / "Packages"
    packages.mkdir()
    for name in ("alpha.rpm", "omega.rpm"):
        (packages / name).write_bytes(b"fixture")
    checked = []

    def check(args, cwd=None):
        checked.append(args[-1])
        if args[-1].endswith("alpha.rpm"):
            return "Header SHA256 digest: OK"
        return "Header V4 RSA/SHA256 Signature, key ID 12345678: OK"

    monkeypatch.setattr(repo, "_run", check)
    with pytest.raises(repo.PublishError, match="signature"):
        repo.verify_rpm_package_signatures(tmp_path)
    assert len(checked) == 1


def test_checks_every_rpm_when_signed(tmp_path, monkeypatch):
    packages = tmp_path / "Packages"
    packages.mkdir()
    for name in ("alpha.rpm", "omega.rpm"):
        (packages / name).write_bytes(b"fixture")
    checked = []

    def check(args, cwd=None):
        checked.append(args[-1])
        return "Header V4 RSA/SHA256 Signature, key ID 12345678: OK"

    monkeypatch.setattr(repo, "_run", check)
    assert repo.verify_rpm_package_signatures(tmp_path)["verified_packages"] == 2
    assert {x.rsplit("/", 1)[-1] for x in checked} == {"alpha.rpm", "omega.rpm"}
