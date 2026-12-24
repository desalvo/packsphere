"""A failed final sync must not leave a certified coordinated capture."""

import os
from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import coordinated_capture as cc


def test_failed_final_directory_sync_rearms_incomplete_marker(tmp_path):
    dest = tmp_path / "capture"
    real_fsync = os.fsync
    failed = False

    def injected_fsync(fd):
        nonlocal failed
        # Inject once, after completion marker removal, at the final sync.
        if not failed and dest.exists() and not (dest / ".capture-incomplete").exists():
            failed = True
            raise OSError("injected directory sync failure")
        return real_fsync(fd)

    with (
        patch.object(cc.offline_bundle, "create", side_effect=lambda d, a, out, **kw: Path(out).write_bytes(b"db")),
        patch.object(cc.s3_recovery, "export_s3", side_effect=lambda c, b, out, **kw: Path(out).mkdir()),
        patch.object(cc.recovery_set, "create", side_effect=lambda b, e, out, **kw: Path(out).write_text("{}")),
        patch.object(cc.recovery_set, "_verify_contents", return_value={"verified": True}),
        patch.object(cc.os, "fsync", side_effect=injected_fsync),
    ):
        with pytest.raises(OSError, match="injected directory sync failure"):
            cc.capture(
                "db",
                "artifacts",
                object(),
                "bucket",
                dest,
                freeze_assertion=lambda: True,
                capture_bucket_configuration=False,
            )

    assert failed
    assert (dest / ".capture-incomplete").is_file()
    assert not (dest / "recovery-set.json").exists()
