from pathlib import Path
from unittest.mock import Mock
import pytest
from packsphere import recovery_run


def test_preflight_local_is_read_only(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        recovery_run.recovery_set, "verify", lambda *a, **k: calls.append("verify") or {"s3_objects": 3}
    )
    dst = tmp_path / "empty"
    result = recovery_run.preflight_only("att", "bundle", "s3", dst)
    assert result["read_only"] is True and result["source_objects"] == 3
    assert calls == ["verify"]
    assert not dst.exists() and not (tmp_path / ".empty.recovery.lock").exists()


def test_preflight_remote_rejects_nonempty_without_writes(tmp_path, monkeypatch):
    monkeypatch.setattr(recovery_run.recovery_set, "verify", lambda *a, **k: {"s3_objects": 2})
    monkeypatch.setattr(recovery_run.recovery_set, "preflight", lambda *a, **k: {"destination_state": "partial"})
    with pytest.raises(ValueError, match="not empty"):
        recovery_run.preflight_only("a", "b", "s", tmp_path / "empty", client=Mock(), bucket="test")
    assert not (tmp_path / "empty").exists()


def test_preflight_remote_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(recovery_run.recovery_set, "verify", lambda *a, **k: {"s3_objects": 0})
    monkeypatch.setattr(recovery_run.recovery_set, "preflight", lambda *a, **k: {"destination_state": "empty"})
    result = recovery_run.preflight_only("a", "b", "s", tmp_path / "empty", client=Mock(), bucket="test")
    assert result["s3_preflight"]["destination_state"] == "empty"


def test_preflight_rejects_existing_local_destination(tmp_path):
    (tmp_path / "existing").mkdir()
    with pytest.raises(FileExistsError):
        recovery_run.preflight_only("a", "b", "s", tmp_path / "existing")


@pytest.mark.parametrize(
    "args",
    [
        ["--preflight-only", "--verify-only"],
        ["--preflight-only", "--resume"],
        ["--preflight-only", "--postgres-destination", "db"],
        ["--preflight-only", "--apply-bucket-configuration"],
    ],
)
def test_preflight_cli_rejects_mutation(args):
    with pytest.raises(SystemExit) as exc:
        recovery_run.main(["a", "b", "c", "/tmp/new", *args])
    assert exc.value.code == 2
