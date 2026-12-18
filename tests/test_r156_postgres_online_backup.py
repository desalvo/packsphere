import os
import subprocess
import pytest
from packsphere.postgres_online_backup import create, OnlineBackupError


def runner(data=b"PGDMPpayload", code=0):
    def call(args, *, stdout, stderr, timeout, check):
        stdout.write(data)
        return subprocess.CompletedProcess(args, code, stderr=b"")

    return call


def test_success_and_private_file(tmp_path):
    target = tmp_path / "database.dump"
    out = create(target, runner=runner())
    assert out["complete"] and out["database_consistent"] and not out["s3_posix_consistent"]
    assert target.read_bytes() == b"PGDMPpayload"
    assert target.stat().st_mode & 0o777 == 0o600


def test_no_overwrite(tmp_path):
    target = tmp_path / "database.dump"
    target.write_bytes(b"original")
    with pytest.raises(OnlineBackupError):
        create(target, runner=runner())
    assert target.read_bytes() == b"original"


@pytest.mark.parametrize("data,code", [(b"", 0), (b"bad dump", 0), (b"PGDMPpartial", 1)])
def test_invalid_dump_removed(tmp_path, data, code):
    target = tmp_path / "database.dump"
    with pytest.raises(OnlineBackupError):
        create(target, runner=runner(data, code))
    assert not target.exists()


def test_timeout_removed(tmp_path):
    def timed_out(*a, **kw):
        raise subprocess.TimeoutExpired("pg_dump", 1)

    target = tmp_path / "database.dump"
    with pytest.raises(OnlineBackupError):
        create(target, runner=timed_out)
    assert not target.exists()


def test_no_password_in_url(tmp_path):
    with pytest.raises(ValueError):
        create(tmp_path / "db", database_url="postgresql://u:secret@host/db", runner=runner())


def test_bad_timeout(tmp_path):
    with pytest.raises(ValueError):
        create(tmp_path / "db", timeout=0, runner=runner())


def test_no_symlink_parent(tmp_path):
    root = tmp_path / "real"
    root.mkdir()
    (tmp_path / "link").symlink_to(root, target_is_directory=True)
    with pytest.raises(OnlineBackupError):
        create(tmp_path / "link" / "db", runner=runner())
