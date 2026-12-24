"""Adversarial rename during marker finalization must not affect a victim."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from packsphere import coordinated_capture as cc


def test_directory_swap_during_final_unlink_revokes_original_only(tmp_path):
    dest = tmp_path / "capture"
    displaced = tmp_path / "displaced"
    victim = tmp_path / "victim"
    victim.mkdir()
    (victim / ".capture-incomplete").write_text("victim marker")
    (victim / "recovery-set.json").write_text("victim evidence")
    real_unlink = os.unlink
    swapped = False

    def adversarial_unlink(path, *args, **kwargs):
        nonlocal swapped
        if path == ".capture-incomplete" and kwargs.get("dir_fd") is not None and not swapped:
            swapped = True
            dest.rename(displaced)
            dest.symlink_to(victim, target_is_directory=True)
        return real_unlink(path, *args, **kwargs)

    with (
        patch.object(cc.offline_bundle, "create", side_effect=lambda d, a, out, **kw: Path(out).write_bytes(b"db")),
        patch.object(cc.s3_recovery, "export_s3", side_effect=lambda c, b, out, **kw: Path(out).mkdir()),
        patch.object(cc.recovery_set, "create", side_effect=lambda b, e, out, **kw: Path(out).write_text("{}")),
        patch.object(cc.recovery_set, "_verify_contents", return_value={"verified": True}),
        patch.object(cc.os, "unlink", side_effect=adversarial_unlink),
    ):
        with pytest.raises(cc.CaptureError, match="replaced"):
            cc.capture(
                "db",
                "artifacts",
                object(),
                "bucket",
                dest,
                freeze_assertion=lambda: True,
                capture_bucket_configuration=False,
            )

    assert swapped
    assert (victim / ".capture-incomplete").read_text() == "victim marker"
    assert (victim / "recovery-set.json").read_text() == "victim evidence"
    assert (displaced / ".capture-incomplete").is_file()
    assert not (displaced / "recovery-set.json").exists()
