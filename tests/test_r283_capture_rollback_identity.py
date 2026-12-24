"""A failed capture must never clean up a swapped directory or foreign evidence."""

from pathlib import Path
from unittest.mock import patch

import pytest
from packsphere import coordinated_capture as cc


def _sources():
    return (
        patch.object(cc.offline_bundle, "create", side_effect=lambda d, a, out, **kw: Path(out).write_bytes(b"db")),
        patch.object(cc.s3_recovery, "export_s3", side_effect=lambda c, b, out, **kw: Path(out).mkdir()),
        patch.object(
            cc.recovery_set, "create", side_effect=lambda b, e, out, **kw: Path(out).write_text("our evidence")
        ),
    )


def test_rollback_does_not_follow_replaced_capture_directory(tmp_path):
    target = tmp_path / "capture"
    victim = tmp_path / "victim"
    victim.mkdir()
    (victim / "recovery-set.json").write_text("foreign evidence")
    (victim / "sentinel").write_text("keep")

    def replace_directory(*args, **kwargs):
        target.rename(tmp_path / "original-capture")
        target.symlink_to(victim, target_is_directory=True)
        raise RuntimeError("injected verify failure")

    a, b, c = _sources()
    with a, b, c, patch.object(cc.recovery_set, "_verify_contents", side_effect=replace_directory):
        with pytest.raises(RuntimeError, match="injected verify failure"):
            cc.capture(
                "db",
                "artifacts",
                object(),
                "bucket",
                target,
                freeze_assertion=lambda: True,
                capture_bucket_configuration=False,
            )
    assert (victim / "recovery-set.json").read_text() == "foreign evidence"
    assert (victim / "sentinel").read_text() == "keep"
    assert not (victim / ".capture-incomplete").exists()


def test_rollback_preserves_replaced_attestation(tmp_path):
    target = tmp_path / "capture"

    def replace_attestation(*args, **kwargs):
        evidence = target / "recovery-set.json"
        evidence.rename(target / "original-evidence")
        evidence.write_text("replacement evidence")
        raise RuntimeError("injected verify failure")

    a, b, c = _sources()
    with a, b, c, patch.object(cc.recovery_set, "_verify_contents", side_effect=replace_attestation):
        with pytest.raises(RuntimeError, match="injected verify failure"):
            cc.capture(
                "db",
                "artifacts",
                object(),
                "bucket",
                target,
                freeze_assertion=lambda: True,
                capture_bucket_configuration=False,
            )
    assert (target / "recovery-set.json").read_text() == "replacement evidence"
    assert (target / ".capture-incomplete").exists()
