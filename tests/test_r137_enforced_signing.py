import pytest
from packsphere.signing_policy import configured_signing_policy, SigningPolicyError
from packsphere.repositories import publish, PublishError

A = "A" * 40
B = "B" * 40


def test_unconfigured_maintains_legacy(monkeypatch):
    monkeypatch.delenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", raising=False)
    monkeypatch.delenv("PACKSPHERE_REPOSITORY_SIGNERS_RETIRED", raising=False)
    assert configured_signing_policy() is None


def test_rotation_and_revocation(monkeypatch):
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", A)
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_RETIRED", B)
    policy = configured_signing_policy()
    assert policy.verify(A) == A
    with pytest.raises(SigningPolicyError):
        policy.verify(B)


def test_empty_policy_is_fail_closed(monkeypatch):
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", "")
    with pytest.raises(SigningPolicyError):
        configured_signing_policy()


def test_unsigned_publication_denied_before_storage(monkeypatch, tmp_path):
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", A)
    with pytest.raises(PublishError, match="requires a signing fingerprint"):
        publish(tmp_path, 1, "proj", "apt", "stable", "bookworm", [("p.deb", tmp_path / "p.deb")])
    assert not (tmp_path / "repositories" / "1" / "proj").exists()


def test_retired_signer_denied_before_storage(monkeypatch, tmp_path):
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", A)
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_RETIRED", B)
    with pytest.raises(PublishError, match="not an active"):
        publish(tmp_path, 1, "proj", "rpm", "stable", "el9", [("p.rpm", tmp_path / "p.rpm")], B)
    assert not (tmp_path / "repositories" / "1" / "proj").exists()
