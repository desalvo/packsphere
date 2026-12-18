from pathlib import Path
import pytest
from packsphere import repositories as repo
from packsphere.signing_policy import SigningPolicy

KEY = "A" * 40


def _key_info(fingerprint):
    return "pub:::::::::\nfpr:::::::::" + fingerprint + ":\n"


def test_isolated_trust_uses_private_db(monkeypatch, tmp_path):
    directory = tmp_path / "keys"
    directory.mkdir()
    (directory / "trusted.asc").write_text("dummy")
    packages = tmp_path / "Packages"
    packages.mkdir()
    (packages / "hello.rpm").write_bytes(b"fake")
    monkeypatch.setenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", str(directory))
    commands = []

    def fake_run(args, cwd=None):
        commands.append(args)
        if args[0] == "gpg":
            return _key_info(KEY)
        if args[0] == "rpmkeys":
            return "Header V4 RSA/SHA256 Signature, key ID aaaaaaaa: OK\n"
        return ""

    monkeypatch.setattr(repo, "_run", fake_run)
    assert repo.verify_rpm_package_signatures(tmp_path, SigningPolicy(frozenset({KEY})))["verified_packages"] == 1
    rpm_import = next(c for c in commands if c[0] == "rpm")
    rpm_check = next(c for c in commands if c[0] == "rpmkeys")
    assert rpm_import[2] == rpm_check[2] and rpm_check[1] == "--dbpath"


@pytest.mark.parametrize("mode", ["unset", "revoked", "symlink", "mismatch"])
def test_trust_fail_closed(monkeypatch, tmp_path, mode):
    directory = tmp_path / "keys"
    directory.mkdir()
    key = directory / "key.asc"
    key.write_text("public")
    if mode == "symlink":
        key.unlink()
        key.symlink_to(tmp_path / "elsewhere")
    if mode != "unset":
        monkeypatch.setenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", str(directory))
    else:
        monkeypatch.delenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", raising=False)
    monkeypatch.setattr(
        repo, "_run", lambda args, cwd=None: _key_info("B" * 40 if mode in ("revoked", "mismatch") else KEY)
    )
    policy = SigningPolicy(frozenset({KEY}), frozenset({"B" * 40}) if mode == "revoked" else frozenset())
    with pytest.raises(repo.PublishError):
        with repo._isolated_rpm_trust(policy):
            pass
