import subprocess
import pytest
from packsphere.postgres_online_backup import restore, OnlineBackupError


def test_nonempty_target_refused_before_restore(tmp_path):
    f = tmp_path / "backup"
    f.write_bytes(b"PGDMPpayload")
    calls = []

    def runner(cmd, **kw):
        calls.append(cmd)
        data = b"NONEMPTY\n" if cmd[0] == "psql" else b""
        return subprocess.CompletedProcess(cmd, 0, stdout=data, stderr=b"")

    with pytest.raises(OnlineBackupError, match="empty"):
        restore(f, target_database_url="postgresql://db/isolated", runner=runner)
    assert [x[0] for x in calls] == ["pg_restore", "psql"]


@pytest.mark.parametrize("payload,status", [(b"", 0), (b"empty\n", 0), (b"EMPTY\n", 1)])
def test_target_preflight_fail_closed(tmp_path, payload, status):
    f = tmp_path / "backup"
    f.write_bytes(b"PGDMPpayload")
    calls = []

    def runner(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(
            cmd, status if cmd[0] == "psql" else 0, stdout=payload if cmd[0] == "psql" else b"", stderr=b""
        )

    with pytest.raises(OnlineBackupError, match="empty"):
        restore(f, target_database_url="postgresql://db/isolated", runner=runner)
    assert [x[0] for x in calls] == ["pg_restore", "psql"]


def test_explicit_bypass_is_visible_and_does_not_clean(tmp_path):
    f = tmp_path / "backup"
    f.write_bytes(b"PGDMPpayload")
    calls = []

    def runner(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    restore(f, target_database_url="postgresql://db/isolated", runner=runner, allow_existing=True)
    assert [x[0] for x in calls] == ["pg_restore", "pg_restore"]
    assert "--clean" not in calls[-1] and "--create" not in calls[-1]
