from contextlib import contextmanager
import pytest
from packsphere.mirror_fencing import distributed_mirror_lock, MirrorBusy


class Connection:
    invalidated = False

    def __init__(self, unlock=True):
        self.unlock = unlock
        self.rollback_count = 0

    def scalar(self, statement, params=None):
        sql = str(statement)
        if "pg_try_advisory_lock" in sql:
            return True
        if "pg_locks" in sql:
            return True
        if "pg_backend_pid" in sql:
            return 101
        if "pg_advisory_unlock" in sql:
            return self.unlock
        raise AssertionError(sql)

    def commit(self):
        pass

    def rollback(self):
        self.rollback_count += 1

    def invalidate(self):
        self.invalidated = True


class Engine:
    class dialect:
        name = "postgresql"

    def __init__(self, conn):
        self.conn = conn

    @contextmanager
    def connect(self):
        yield self.conn


def test_unlock_confirms_ownership():
    conn = Connection()
    with distributed_mirror_lock(Engine(conn), "mirror"):
        pass
    assert conn.rollback_count == 0


def test_unlock_false_fails_closed():
    conn = Connection(unlock=False)
    with pytest.raises(MirrorBusy, match="not owned at release"):
        with distributed_mirror_lock(Engine(conn), "mirror"):
            pass
    assert conn.rollback_count == 1


def test_invalidated_connection_does_not_unlock_on_reconnect():
    conn = Connection(unlock=False)
    with distributed_mirror_lock(Engine(conn), "mirror"):
        conn.invalidated = True
    assert conn.rollback_count == 0
