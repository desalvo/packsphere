from contextlib import contextmanager
import pytest
from packsphere.mirror_fencing import distributed_mirror_lock, MirrorBusy


class FakeConnection:
    invalidated = False

    def __init__(self, *, pids=(41, 41, 41, 41, 41), lock_present=True):
        self.pids = iter(pids)
        self.lock_present = lock_present
        self.unlocked = False

    def scalar(self, statement, params=None):
        sql = str(statement)
        if "pg_try_advisory_lock" in sql:
            return True
        if "pg_backend_pid()" in sql and "pg_locks" not in sql:
            return next(self.pids)
        if "pg_locks" in sql:
            return self.lock_present
        if "pg_advisory_unlock" in sql:
            self.unlocked = True
            return True
        raise AssertionError(sql)

    def execute(self, statement, params=None):
        if "pg_advisory_unlock" in str(statement):
            self.unlocked = True

    def commit(self):
        pass

    def invalidate(self):
        self.invalidated = True


class FakeEngine:
    class dialect:
        name = "postgresql"

    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def connect(self):
        yield self.connection


def test_stable_session_allows_work():
    conn = FakeConnection()
    with distributed_mirror_lock(FakeEngine(conn), "a") as guard:
        guard()
    assert conn.unlocked


def test_backend_replacement_is_rejected():
    conn = FakeConnection(pids=(41, 42))
    with pytest.raises(MirrorBusy, match="replaced"):
        with distributed_mirror_lock(FakeEngine(conn), "a"):
            pass


def test_session_without_advisory_lock_is_rejected():
    conn = FakeConnection(lock_present=False)
    with pytest.raises(MirrorBusy, match="lost"):
        with distributed_mirror_lock(FakeEngine(conn), "a"):
            pass
