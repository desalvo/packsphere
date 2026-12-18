"""Recovery CLI and stage must propagate attestation authentication policy."""

from unittest.mock import Mock, patch
import pytest
from packsphere import recovery_run

CERT = {"bundle_sha256": "a", "s3_objects": 0}


def test_stage_rejects_authentication_failure_before_local_mutation(tmp_path):
    destination = tmp_path / "stage"
    with patch.object(recovery_run.recovery_set, "verify", side_effect=ValueError("authentication failed")) as verify:
        with pytest.raises(ValueError, match="authentication failed"):
            recovery_run.stage(
                "att", "bundle", "export", destination, hmac_key_file="secret", require_authentication=True
            )
    verify.assert_called_once()
    assert verify.call_args.kwargs["hmac_key_file"] == "secret"
    assert verify.call_args.kwargs["require_authentication"] is True
    assert not destination.exists()


def test_verify_only_requires_authentication_before_checkpoint_read(tmp_path):
    lock = tmp_path.parent / ("." + tmp_path.name + ".recovery.lock")
    lock.write_bytes(b"")
    lock.chmod(0o600)
    with patch.object(recovery_run.recovery_set, "verify", side_effect=ValueError("authentication required")) as verify:
        with pytest.raises(ValueError, match="authentication required"):
            recovery_run.verify_staged("a", "b", "c", tmp_path, hmac_key_file="key", require_authentication=True)
    assert verify.call_args.kwargs["require_authentication"] is True
    assert verify.call_args.kwargs["hmac_key_file"] == "key"


def test_authenticated_remote_preflight_receives_key(tmp_path):
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=CERT),
        patch.object(
            recovery_run.recovery_set, "preflight", side_effect=ValueError("stop after preflight")
        ) as preflight,
    ):
        with pytest.raises(ValueError, match="stop after preflight"):
            recovery_run.stage(
                "a",
                "b",
                "c",
                tmp_path / "stage",
                client=Mock(),
                bucket="test",
                hmac_key_file="key",
                require_authentication=True,
            )
    assert preflight.call_args.kwargs["hmac_key_file"] == "key"
    assert preflight.call_args.kwargs["require_authentication"] is True


def test_cli_forwards_key_and_policy():
    with patch.object(recovery_run, "verify_staged", return_value={"verified": True}) as verify:
        assert (
            recovery_run.main(
                ["a", "b", "c", "dest", "--verify-only", "--hmac-key-file", "secret", "--require-authentication"]
            )
            == 0
        )
    assert verify.call_args.kwargs["hmac_key_file"] == "secret"
    assert verify.call_args.kwargs["require_authentication"] is True
