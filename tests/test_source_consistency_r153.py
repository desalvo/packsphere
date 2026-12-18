from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere import source_consistency as sc, coordinated_capture as cc


def test_witness_detects_content_and_added_files(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"a")
    root = tmp_path / "root"
    root.mkdir()
    (root / "one").write_bytes(b"one")
    before = sc.inventory(db, root)
    assert before == sc.inventory(db, root)
    (root / "one").write_bytes(b"two")
    assert before != sc.inventory(db, root)
    (root / "two").write_bytes(b"two")
    assert len(sc.inventory(db, root)) == 3


def test_witness_refuses_symlinks_and_limits(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"data")
    root = tmp_path / "root"
    root.mkdir()
    (root / "link").symlink_to(db)
    with pytest.raises((OSError, sc.SourceConsistencyError)):
        sc.inventory(db, root)
    (root / "link").unlink()
    with pytest.raises(sc.SourceConsistencyError, match="bytes"):
        sc.inventory(db, root, max_bytes=1)


def test_capture_refuses_changed_source_before_attestation(tmp_path):
    db = tmp_path / "db"
    db.write_bytes(b"first")
    root = tmp_path / "root"
    root.mkdir()
    (root / "a").write_bytes(b"one")
    target = tmp_path / "capture"

    def bundle(*args, **kwargs):
        Path(args[2]).write_bytes(b"bundle")
        (root / "a").write_bytes(b"two")

    with (
        patch.object(cc.offline_bundle, "create", side_effect=bundle),
        patch.object(cc.s3_recovery, "export_s3", side_effect=lambda *a, **k: Path(a[2]).mkdir()),
        patch.object(cc.s3_bucket_configuration, "capture", side_effect=lambda *a: Path(a[2]).write_text("{}")),
    ):
        with pytest.raises(cc.CaptureError, match="changed"):
            cc.capture(db, root, object(), "bucket", target, freeze_assertion=lambda: True, verify_local_sources=True)
    assert not (target / "recovery-set.json").exists()
