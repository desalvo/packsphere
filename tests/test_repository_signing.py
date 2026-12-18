from pathlib import Path
import pytest
from packsphere import repositories as r

FPR = "A" * 40


def test_signature_fingerprint_pin(monkeypatch, tmp_path):
    file = tmp_path / "Release"
    file.write_text("release")
    sig = tmp_path / "Release.gpg"
    sig.write_text("signature")
    monkeypatch.setattr(r, "_run", lambda args, cwd=None: "[GNUPG:] VALIDSIG " + FPR + " 2026 0 4\n")
    assert r.verify_signature(file, sig, FPR)["verified"]
    with pytest.raises(r.PublishError, match="Unexpected"):
        r.verify_signature(file, sig, "B" * 40)
    with pytest.raises(r.PublishError, match="Invalid"):
        r.verify_signature(file, sig, "../unsafe")


def test_signature_missing_validsig(monkeypatch, tmp_path):
    p = tmp_path / "repomd.xml"
    p.write_text("x")
    monkeypatch.setattr(r, "_run", lambda args, cwd=None: "[GNUPG:] BADSIG something\n")
    with pytest.raises(r.PublishError, match="valid signer"):
        r.verify_signature(p)


def test_rollback_rejects_corrupted_generation(tmp_path):
    base = tmp_path / "repositories" / "1" / "p" / "apt" / "stable" / "noble"
    folder = base / "generations" / ("a" * 32)
    folder.mkdir(parents=True)
    (folder / "SHA256SUMS").write_text("f" * 64 + "  Release\n")
    (folder / "Release").write_text("wrong")
    with pytest.raises(r.PublishError, match="mismatch"):
        r.rollback(tmp_path, 1, "p", "apt", "stable", "noble", "a" * 32)
    assert not (base / "CURRENT").exists()


def test_apt_requires_same_key_for_both_metadata_signatures(monkeypatch, tmp_path):
    base = tmp_path / "repo"
    generation = "a" * 32
    folder = base / "generations" / generation / "dists" / "stable"
    folder.mkdir(parents=True)
    for filename in ("Release", "Release.gpg", "InRelease"):
        (folder / filename).write_text(filename)
    monkeypatch.setattr(r, "verify_generation", lambda *args: {"verified": True})
    calls = []

    def verify(file, signature=None, fingerprint=None):
        calls.append(file.name)
        return {"verified": True, "signer": ("B" if file.name == "InRelease" else "A") * 40}

    monkeypatch.setattr(r, "verify_signature", verify)
    with pytest.raises(r.PublishError, match="different signing keys"):
        r.verify_repository_signatures(base, generation, "apt", "stable")
    assert calls == ["Release", "InRelease"]


def test_apt_matching_signing_keys_succeed(monkeypatch, tmp_path):
    base = tmp_path / "repo"
    generation = "b" * 32
    folder = base / "generations" / generation / "dists" / "stable"
    folder.mkdir(parents=True)
    for filename in ("Release", "Release.gpg", "InRelease"):
        (folder / filename).write_text(filename)
    monkeypatch.setattr(r, "verify_generation", lambda *args: {"verified": True})
    monkeypatch.setattr(r, "verify_signature", lambda *args, **kw: {"verified": True, "signer": FPR})
    result = r.verify_repository_signatures(base, generation, "apt", "stable", FPR)
    assert result["signer"] == FPR
