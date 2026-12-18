"""Capture session fencing and late-completion revocation."""

from unittest.mock import patch

import pytest

from packsphere import coordinated_capture as cc
from packsphere.mirror_fencing import MirrorBusy
from test_r216_acquisition_fencing import Connection, Engine


def _finished(target, *_args, **_kwargs):
    target.mkdir(mode=0o700)
    (target / "recovery-set.json").write_text("signed recovery evidence")
    return {"complete": True, "attestation": str(target / "recovery-set.json")}


def test_distributed_capture_requires_explicit_engine_and_resource(tmp_path):
    with pytest.raises(cc.CaptureError, match="required"):
        cc.capture(
            "db",
            "artifacts",
            None,
            "bucket",
            tmp_path / "one",
            freeze_assertion=lambda: True,
            require_distributed_lock=True,
        )
    with pytest.raises(cc.CaptureError, match="resource identity"):
        cc.capture(
            "db",
            "artifacts",
            None,
            "bucket",
            tmp_path / "two",
            freeze_assertion=lambda: True,
            distributed_lock_engine=Engine(Connection(None)),
        )
    assert not (tmp_path / "one").exists()
    assert not (tmp_path / "two").exists()


def test_distributed_lock_busy_refuses_capture_before_io(tmp_path):
    with pytest.raises(MirrorBusy, match="already running"):
        cc.capture(
            "db",
            "artifacts",
            None,
            "bucket",
            tmp_path / "capture",
            freeze_assertion=lambda: True,
            distributed_lock_engine=Engine(Connection("busy")),
            distributed_lock_resource="s3://region/bucket",
        )
    assert not (tmp_path / "capture").exists()


def test_successful_distributed_capture_keeps_attestation(tmp_path):
    target = tmp_path / "capture"
    with patch.object(cc, "_capture_locked", side_effect=_finished):
        result = cc.capture(
            "db",
            "artifacts",
            None,
            "bucket",
            target,
            freeze_assertion=lambda: "generation-8",
            expected_freeze_token="generation-8",
            distributed_lock_engine=Engine(Connection(None)),
            distributed_lock_resource="cluster-A/bucket",
        )
    assert result["complete"] is True
    assert (target / "recovery-set.json").exists()
    assert not (target / ".capture-incomplete").exists()


def test_lost_freeze_after_local_lock_exit_revokes_completion(tmp_path):
    target = tmp_path / "capture"
    calls = 0

    def freeze():
        nonlocal calls
        calls += 1
        return "old" if calls <= 1 else "new"

    with patch.object(cc, "_capture_locked", side_effect=_finished):
        with pytest.raises(cc.CaptureError, match="not verifiably held"):
            cc.capture("db", "artifacts", None, "bucket", target, freeze_assertion=freeze, expected_freeze_token="old")
    assert (target / ".capture-incomplete").exists()
    assert not (target / "recovery-set.json").exists()


def test_distributed_session_loss_after_finalization_revokes_completion(tmp_path):
    target = tmp_path / "capture"

    class LostOnExit(Connection):
        def __init__(self):
            super().__init__(None)
            self.lock_queries = 0

        def scalar(self, statement, params=None):
            if "pg_locks" in str(statement):
                self.lock_queries += 1
                return self.lock_queries < 3
            return super().scalar(statement, params)

    connection = LostOnExit()
    with patch.object(cc, "_capture_locked", side_effect=_finished):
        with pytest.raises(MirrorBusy, match="lock was lost"):
            cc.capture(
                "db",
                "artifacts",
                None,
                "bucket",
                target,
                freeze_assertion=lambda: True,
                distributed_lock_engine=Engine(connection),
                distributed_lock_resource="cluster-A/bucket",
            )
    assert connection.invalidated
    assert (target / ".capture-incomplete").exists()
    assert not (target / "recovery-set.json").exists()


def test_late_rollback_does_not_remove_replaced_attestation(tmp_path):
    target = tmp_path / "capture"
    target.mkdir()
    original = target / "recovery-set.json"
    original.write_text("original")
    info = original.stat()
    original.rename(target / "retained-original")
    original.write_text("new evidence")
    cc._revoke_late_completion(target, (target.stat().st_dev, target.stat().st_ino), (info.st_dev, info.st_ino))
    assert original.read_text() == "new evidence"
    assert (target / ".capture-incomplete").exists()


def test_local_lock_failure_after_finalization_revokes_completion(tmp_path):
    from contextlib import contextmanager

    target = tmp_path / "capture"

    @contextmanager
    def local_lock(_parent):
        yield
        raise cc.CaptureError("local lock pathname replaced on exit")

    with (
        patch.object(cc, "_exclusive_capture_parent", local_lock),
        patch.object(cc, "_capture_locked", side_effect=_finished),
    ):
        with pytest.raises(cc.CaptureError, match="pathname replaced"):
            cc.capture("db", "artifacts", None, "bucket", target, freeze_assertion=lambda: True)
    assert (target / ".capture-incomplete").exists()
    assert not (target / "recovery-set.json").exists()


def test_sqlite_engine_is_rejected_in_strict_distributed_mode(tmp_path):
    class SQLiteEngine:
        class dialect:
            name = "sqlite"

    with pytest.raises(MirrorBusy, match="requires PostgreSQL"):
        cc.capture(
            "db",
            "artifacts",
            None,
            "bucket",
            tmp_path / "capture",
            freeze_assertion=lambda: True,
            distributed_lock_engine=SQLiteEngine(),
            distributed_lock_resource="cluster-A/bucket",
            require_distributed_lock=True,
        )
    assert not (tmp_path / "capture").exists()
