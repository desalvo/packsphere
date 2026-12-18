import subprocess
import pytest
from packsphere.postgres_online_backup import restore, OnlineBackupError


def fake_run(calls, fail_at=None):
    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(
            argv, 1 if len(calls) == fail_at else 0, stdout=(b"EMPTY\n" if argv[0] == "psql" else b""), stderr=b""
        )

    return run


def test_restore_checks_then_applies(tmp_path):
    archive = tmp_path / "x.dump"
    archive.write_bytes(b"PGDMPpayload")
    calls = []
    result = restore(archive, target_database_url="postgresql://db.example/new_database", runner=fake_run(calls))
    assert result["complete"] and not result["automatic_activation"]
    assert "--list" in calls[0][0] and "--single-transaction" in calls[2][0]
    assert "--clean" not in calls[2][0] and "--create" not in calls[2][0]
    assert calls[0][1]["pass_fds"] == calls[2][1]["pass_fds"]


def test_failure_does_not_claim_success(tmp_path):
    archive = tmp_path / "x.dump"
    archive.write_bytes(b"PGDMPpayload")
    with pytest.raises(OnlineBackupError, match="Restore failed"):
        restore(archive, target_database_url="postgresql://db.example/new_database", runner=fake_run([], fail_at=3))


@pytest.mark.parametrize("invalid", ["postgresql://a:password@host/new", "postgresql://host/", "sqlite:///db", None])
def test_unsafe_target_rejected(tmp_path, invalid):
    archive = tmp_path / "x.dump"
    archive.write_bytes(b"PGDMPpayload")
    with pytest.raises(ValueError):
        restore(archive, target_database_url=invalid)


def test_symlink_and_invalid_backup_rejected(tmp_path):
    source = tmp_path / "wrong.dump"
    source.write_bytes(b"INVALID")
    linked = tmp_path / "link.dump"
    linked.symlink_to(source)
    for archive in (source, linked):
        with pytest.raises(OnlineBackupError):
            restore(archive, target_database_url="postgresql://db/new", runner=fake_run([]))


def test_archive_list_failure_prevents_restore(tmp_path):
    archive = tmp_path / "x.dump"
    archive.write_bytes(b"PGDMPpayload")
    calls = []
    with pytest.raises(OnlineBackupError, match="inspection failed"):
        restore(archive, target_database_url="postgresql://db/new", runner=fake_run(calls, fail_at=1))
    assert len(calls) == 1
