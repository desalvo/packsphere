from pathlib import Path
import pytest
from packsphere import repositories as repo
from packsphere.signing_policy import SigningPolicy

F = "A" * 40


def test_missing_directory(monkeypatch):
    monkeypatch.delenv("PACKSPHERE_APT_TRUSTED_KEY_DIR", raising=False)
    with pytest.raises(repo.PublishError, match="absolute trusted"):
        with repo._isolated_apt_trust(SigningPolicy(frozenset({F}))):
            pass


def test_operator_key_is_imported_in_private_home(tmp_path, monkeypatch):
    path = tmp_path / "keys"
    path.mkdir(mode=0o700)
    (path / "signer.asc").write_bytes(b"fake public key")
    monkeypatch.setenv("PACKSPHERE_APT_TRUSTED_KEY_DIR", str(path))
    calls = []

    def fake_run(args, cwd=None):
        calls.append(args)
        return f"fpr:::::::::{F}:\n" if "--show-keys" in args else ""

    monkeypatch.setattr(repo, "_run", fake_run)
    with repo._isolated_apt_trust(SigningPolicy(frozenset({F}))) as home:
        assert Path(home).exists()
        assert len([x for x in calls if "--import" in x]) == 1
        assert all("--homedir" in x for x in calls)
    assert not Path(home).exists()


def test_unauthorized_fingerprint(tmp_path, monkeypatch):
    path = tmp_path / "keys"
    path.mkdir()
    (path / "key.asc").write_bytes(b"key")
    monkeypatch.setenv("PACKSPHERE_APT_TRUSTED_KEY_DIR", str(path))
    monkeypatch.setattr(repo, "_run", lambda args, cwd=None: f"fpr:::::::::{'B' * 40}:\n")
    with pytest.raises(repo.PublishError, match="not authorized"):
        with repo._isolated_apt_trust(SigningPolicy(frozenset({F}))):
            pass


def test_group_writable_directory_fails(tmp_path, monkeypatch):
    path = tmp_path / "keys"
    path.mkdir()
    path.chmod(0o770)
    monkeypatch.setenv("PACKSPHERE_APT_TRUSTED_KEY_DIR", str(path))
    with pytest.raises(repo.PublishError, match="Unsafe APT trusted"):
        with repo._isolated_apt_trust(SigningPolicy(frozenset({F}))):
            pass
