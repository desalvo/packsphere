from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as capture


def test_requires_external_freeze(tmp_path):
    with pytest.raises(capture.CaptureError, match="mandatory"):
        capture.capture("db", "assets", None, "bucket", tmp_path / "capture", freeze_assertion=None)
    with pytest.raises(capture.CaptureError, match="not verifiably held"):
        capture.capture("db", "assets", None, "bucket", tmp_path / "capture", freeze_assertion=lambda: False)
    assert not (tmp_path / "capture").exists()


def test_capture_end_to_end_contract(tmp_path):
    path = tmp_path / "capture"
    checks = []

    def freeze():
        checks.append(1)
        return True

    def fake_bundle(db, artifacts, destination, **kwargs):
        assert kwargs["quiesced"] is True
        Path(destination).write_bytes(b"bundle")

    def fake_s3(client, bucket, destination, **kwargs):
        assert kwargs["all_namespaces"] and kwargs["verify_source_after"]
        Path(destination).mkdir()

    def fake_conf(client, bucket, destination, **kwargs):
        Path(destination).write_text("{}")

    def fake_attest(bundle, root, destination, **kwargs):
        assert kwargs["writers_stopped"] is True
        Path(destination).write_text("{}")

    with (
        patch.object(capture.offline_bundle, "create", side_effect=fake_bundle),
        patch.object(capture.s3_recovery, "export_s3", side_effect=fake_s3),
        patch.object(capture.s3_bucket_configuration, "capture", side_effect=fake_conf),
        patch.object(capture.recovery_set, "create", side_effect=fake_attest),
        patch.object(capture.recovery_set, "_verify_contents", return_value={"verified": True}),
    ):
        result = capture.capture("db", "files", object(), "bucket", path, freeze_assertion=freeze)
    assert result["complete"] and len(checks) >= 6
    assert (path / "recovery-set.json").exists()


def test_lost_freeze_prevents_attestation(tmp_path):
    path = tmp_path / "capture"
    calls = []

    def freeze():
        calls.append(1)
        return len(calls) < 3

    with (
        patch.object(capture.offline_bundle, "create", side_effect=lambda *a, **k: None),
        patch.object(capture.s3_recovery, "export_s3") as export,
    ):
        with pytest.raises(capture.CaptureError):
            capture.capture("db", "files", object(), "bucket", path, freeze_assertion=freeze)
        export.assert_not_called()
    assert not (path / "recovery-set.json").exists()


def test_attestation_removed_after_lost_freeze(tmp_path):
    path = tmp_path / "capture"

    def freeze():
        freeze.counter += 1
        return freeze.counter < 7

    freeze.counter = 0
    with (
        patch.object(capture.offline_bundle, "create"),
        patch.object(capture.s3_recovery, "export_s3"),
        patch.object(capture.s3_bucket_configuration, "capture"),
        patch.object(capture.recovery_set, "create", side_effect=lambda b, e, a, **k: Path(a).write_text("{}")),
        patch.object(capture.recovery_set, "_verify_contents", return_value={"verified": True}),
    ):
        with pytest.raises(capture.CaptureError):
            capture.capture("db", "files", object(), "bucket", path, freeze_assertion=freeze)
    assert not (path / "recovery-set.json").exists()


@pytest.mark.parametrize("bad_report", [None, {}, {"verified": False}, {"verified": 1}])
def test_capture_rejects_unverified_attestation(tmp_path, bad_report):
    destination = tmp_path / "capture"

    def write_bundle(*args, **kwargs):
        Path(args[2]).write_bytes(b"bundle")

    def write_export(*args, **kwargs):
        Path(args[2]).mkdir()

    def write_config(*args, **kwargs):
        Path(args[2]).write_text("{}")

    def write_attestation(*args, **kwargs):
        Path(args[2]).write_text("{}")

    with (
        patch.object(capture.offline_bundle, "create", side_effect=write_bundle),
        patch.object(capture.s3_recovery, "export_s3", side_effect=write_export),
        patch.object(capture.s3_bucket_configuration, "capture", side_effect=write_config),
        patch.object(capture.recovery_set, "create", side_effect=write_attestation),
        patch.object(capture.recovery_set, "_verify_contents", return_value=bad_report),
    ):
        with pytest.raises(capture.CaptureError, match="did not explicitly succeed"):
            capture.capture("db", "assets", object(), "bucket", destination, freeze_assertion=lambda: True)
    assert not (destination / "recovery-set.json").exists()


def test_capture_requires_freeze_after_final_durability(tmp_path):
    destination = tmp_path / "capture"
    checks = []

    def freeze():
        checks.append(True)
        return len(checks) < 8

    with (
        patch.object(capture.offline_bundle, "create"),
        patch.object(capture.s3_recovery, "export_s3"),
        patch.object(capture.s3_bucket_configuration, "capture"),
        patch.object(capture.recovery_set, "create", side_effect=lambda b, e, a, **k: Path(a).write_text("{}")),
        patch.object(capture.recovery_set, "_verify_contents", return_value={"verified": True}),
    ):
        with pytest.raises(capture.CaptureError, match="freeze"):
            capture.capture("db", "assets", object(), "bucket", destination, freeze_assertion=freeze)
    assert not (destination / "recovery-set.json").exists()
