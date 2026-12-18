import pytest
from packsphere.signing_policy import SigningPolicy, SigningPolicyError
from packsphere import repositories as r

A = "A" * 40
B = "B" * 40
C = "C" * 40


def test_trusted_rotation_window_and_revocation():
    overlap = SigningPolicy(frozenset({A.lower(), B}))
    assert overlap.verify(A) == A
    assert overlap.verify(B) == B
    revoked = SigningPolicy(frozenset({B}), frozenset({A}))
    assert revoked.verify(B) == B
    with pytest.raises(SigningPolicyError, match="not an active"):
        revoked.verify(A)
    with pytest.raises(SigningPolicyError, match="not an active"):
        overlap.verify(C)


def test_invalid_or_contradictory_configuration():
    for fpr in ("../bad", "A" * 39, "", "Z" * 40):
        with pytest.raises(SigningPolicyError):
            SigningPolicy(frozenset({fpr}))
    with pytest.raises(SigningPolicyError):
        SigningPolicy(frozenset())
    with pytest.raises(SigningPolicyError):
        SigningPolicy(frozenset({A}), frozenset({A.lower()}))


def test_rpm_metadata_policy_enforced(monkeypatch, tmp_path):
    gen = "a" * 32
    folder = tmp_path / "generations" / gen / "repodata"
    folder.mkdir(parents=True)
    (folder / "repomd.xml.asc").write_text("signature")
    monkeypatch.setattr(r, "verify_generation", lambda *args: {"verified_files": 2})
    monkeypatch.setattr(r, "verify_signature", lambda *args, **kwargs: {"verified": True, "signer": A})
    from contextlib import nullcontext

    monkeypatch.setattr(r, "_isolated_apt_trust", lambda policy: nullcontext(None))
    monkeypatch.setattr(r, "verify_rpm_package_signatures", lambda *args: {"verified_packages": 1})
    assert r.verify_repository_signatures(tmp_path, gen, "rpm", "stable", policy=SigningPolicy(frozenset({A})))[
        "verified"
    ]
    with pytest.raises(r.PublishError, match="not an active"):
        r.verify_repository_signatures(
            tmp_path, gen, "rpm", "stable", policy=SigningPolicy(frozenset({B}), frozenset({A}))
        )


def test_apt_signer_policy_enforced(monkeypatch, tmp_path):
    gen = "b" * 32
    folder = tmp_path / "generations" / gen / "dists" / "stable"
    folder.mkdir(parents=True)
    for name in ("Release", "Release.gpg", "InRelease"):
        (folder / name).write_text(name)
    monkeypatch.setattr(r, "verify_generation", lambda *args: {})
    monkeypatch.setattr(r, "verify_signature", lambda *args, **kwargs: {"verified": True, "signer": A})
    from contextlib import nullcontext

    monkeypatch.setattr(r, "_isolated_apt_trust", lambda policy: nullcontext(None))
    with pytest.raises(r.PublishError, match="not an active"):
        r.verify_repository_signatures(tmp_path, gen, "apt", "stable", policy=SigningPolicy(frozenset({B})))
