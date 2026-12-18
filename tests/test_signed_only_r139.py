import pytest
from packsphere.signing_policy import SigningPolicyError, configured_signing_policy, signed_repositories_required
from packsphere.repositories import publish, rollback


def test_default_legacy(monkeypatch):
    monkeypatch.delenv("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", raising=False)
    monkeypatch.delenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", raising=False)
    assert configured_signing_policy() is None


@pytest.mark.parametrize("value", ["true", "1", "TRUE"])
def test_strict_requires_allowlist(monkeypatch, value):
    monkeypatch.setenv("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", value)
    monkeypatch.delenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", raising=False)
    with pytest.raises(SigningPolicyError):
        configured_signing_policy()


def test_invalid_boolean_rejected(monkeypatch):
    monkeypatch.setenv("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", "treu")
    with pytest.raises(SigningPolicyError):
        signed_repositories_required()


def test_strict_valid_policy(monkeypatch):
    monkeypatch.setenv("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", "true")
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", "A" * 40)
    assert configured_signing_policy().verify("a" * 40) == "A" * 40


def test_strict_publish_before_storage(monkeypatch, tmp_path):
    monkeypatch.setenv("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", "true")
    monkeypatch.delenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", raising=False)
    with pytest.raises(SigningPolicyError):
        publish(tmp_path, 1, "repo", "apt", "stable", "jammy", [("a.deb", tmp_path / "a.deb")])
    assert not (tmp_path / "repositories").exists()


def test_strict_rollback_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setenv("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", "true")
    monkeypatch.delenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", raising=False)
    with pytest.raises(Exception):
        rollback(tmp_path, 1, "repo", "apt", "stable", "jammy", "a" * 32)
