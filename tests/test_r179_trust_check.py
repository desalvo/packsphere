import contextlib
import json
import pytest

from packsphere import trust_check
from packsphere.signing_policy import SigningPolicy, SigningPolicyError
from packsphere.repositories import PublishError

F = "A" * 40


def test_both_stores_checked(monkeypatch):
    seen = []
    monkeypatch.setattr(trust_check, "configured_signing_policy", lambda: SigningPolicy(frozenset({F})))

    @contextlib.contextmanager
    def ctx(name):
        seen.append(name)
        yield "/unused"

    monkeypatch.setattr(trust_check, "_isolated_apt_trust", lambda p: ctx("apt"))
    monkeypatch.setattr(trust_check, "_isolated_rpm_trust", lambda p: ctx("rpm"))
    result = trust_check.inspect_trust()
    assert result["verified"] and seen == ["apt", "rpm"]
    assert result["active_fingerprints"] == [F]


def test_refuses_missing_policy(monkeypatch):
    monkeypatch.setattr(trust_check, "configured_signing_policy", lambda: None)
    with pytest.raises(SigningPolicyError):
        trust_check.inspect_trust()


def test_refuses_partial_success(monkeypatch, tmp_path):
    monkeypatch.setattr(trust_check, "configured_signing_policy", lambda: SigningPolicy(frozenset({F})))
    monkeypatch.setattr(trust_check, "_isolated_apt_trust", lambda p: contextlib.nullcontext(str(tmp_path)))

    @contextlib.contextmanager
    def fail(p):
        raise PublishError("missing RPM signer")
        yield

    monkeypatch.setattr(trust_check, "_isolated_rpm_trust", fail)
    with pytest.raises(PublishError):
        trust_check.inspect_trust()


def test_cli_failure_is_nonzero_and_json(monkeypatch, capsys):
    monkeypatch.setattr(trust_check, "configured_signing_policy", lambda: None)
    assert trust_check.main(["--format", "apt"]) == 1
    assert json.loads(capsys.readouterr().err)["verified"] is False


def test_select_single_format(monkeypatch, tmp_path):
    monkeypatch.setattr(trust_check, "configured_signing_policy", lambda: SigningPolicy(frozenset({F})))
    monkeypatch.setattr(trust_check, "_isolated_apt_trust", lambda p: contextlib.nullcontext(str(tmp_path)))
    monkeypatch.setattr(
        trust_check, "_isolated_rpm_trust", lambda p: (_ for _ in ()).throw(AssertionError("rpm called"))
    )
    assert trust_check.inspect_trust(apt=True, rpm=False)["formats"] == ["apt"]
