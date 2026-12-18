from pathlib import Path
from contextlib import nullcontext
import pytest
from packsphere import repositories as r
from packsphere.signing_policy import SigningPolicy

FPR = "A" * 24 + "1234567890ABCDEF"


def make_pkg(tmp_path):
    p = tmp_path / "Packages"
    p.mkdir()
    (p / "example.rpm").write_bytes(b"test")


def test_approved_rpm_key_id(monkeypatch, tmp_path):
    make_pkg(tmp_path)
    # This legacy suite isolates key-ID parsing; r141 tests validate real isolated trust.
    monkeypatch.setattr(r, "_isolated_rpm_trust", lambda policy: nullcontext("/test/isolated-rpm-db"))
    monkeypatch.setattr(r, "_run", lambda *a, **k: "Header V4 RSA/SHA256 Signature, key ID 1234567890abcdef: OK")
    assert r.verify_rpm_package_signatures(tmp_path, SigningPolicy(frozenset({FPR})))["verified_packages"] == 1


def test_unapproved_or_unknown_key(monkeypatch, tmp_path):
    make_pkg(tmp_path)
    # This legacy suite isolates key-ID parsing; r141 tests validate real isolated trust.
    monkeypatch.setattr(r, "_isolated_rpm_trust", lambda policy: nullcontext("/test/isolated-rpm-db"))
    monkeypatch.setattr(r, "_run", lambda *a, **k: "Header V4 RSA/SHA256 Signature, key ID deadbeefcafebabe: OK")
    with pytest.raises(r.PublishError, match="not uniquely authorized"):
        r.verify_rpm_package_signatures(tmp_path, SigningPolicy(frozenset({FPR})))


def test_ambiguous_fingerprint_key_id(monkeypatch, tmp_path):
    make_pkg(tmp_path)
    # This legacy suite isolates key-ID parsing; r141 tests validate real isolated trust.
    monkeypatch.setattr(r, "_isolated_rpm_trust", lambda policy: nullcontext("/test/isolated-rpm-db"))
    monkeypatch.setattr(r, "_run", lambda *a, **k: "Header V4 RSA/SHA256 Signature, key ID 1234567890abcdef: OK")
    with pytest.raises(r.PublishError, match="not uniquely authorized"):
        r.verify_rpm_package_signatures(tmp_path, SigningPolicy(frozenset({FPR, "B" * 24 + "1234567890ABCDEF"})))


def test_missing_key_id_rejected(monkeypatch, tmp_path):
    make_pkg(tmp_path)
    # This legacy suite isolates key-ID parsing; r141 tests validate real isolated trust.
    monkeypatch.setattr(r, "_isolated_rpm_trust", lambda policy: nullcontext("/test/isolated-rpm-db"))
    monkeypatch.setattr(r, "_run", lambda *a, **k: "Header V4 RSA/SHA256 Signature: OK")
    with pytest.raises(r.PublishError, match="not available"):
        r.verify_rpm_package_signatures(tmp_path, SigningPolicy(frozenset({FPR})))
