from contextlib import contextmanager
import pytest
from packsphere.mirror_fencing import distributed_mirror_lock


class Conn:
    invalidated = False

    def __init__(self, fail_pid=False, fail_unlock=False):
        self.fail_pid = fail_pid
        self.fail_unlock = fail_unlock
        self.unlocks = 0
        self.invalidates = 0
        self.rollbacks = 0

    def scalar(self, stmt, params=None):
        q = str(stmt)
        if "pg_try_advisory_lock" in q:
            return True
        if "pg_backend_pid" in q and "pg_locks" not in q:
            if self.fail_pid:
                raise RuntimeError("pid lookup failed")
            return 2
        if "pg_locks" in q:
            return True
        if "pg_advisory_unlock" in q:
            self.unlocks += 1
            if self.fail_unlock:
                raise RuntimeError("unlock failed")
            return True
        raise AssertionError(q)

    def commit(self):
        pass

    def rollback(self):
        self.rollbacks += 1

    def invalidate(self):
        self.invalidates += 1
        self.invalidated = True


class Engine:
    class dialect:
        name = "postgresql"

    def __init__(self, conn):
        self.conn = conn

    @contextmanager
    def connect(self):
        yield self.conn


def test_pid_lookup_failure_releases_lock():
    c = Conn(fail_pid=True)
    with pytest.raises(RuntimeError, match="pid lookup failed"):
        with distributed_mirror_lock(Engine(c), "mirror"):
            pass
    assert c.unlocks == 1 and c.rollbacks == 1 and c.invalidates == 0


def test_failed_cleanup_invalidates_connection():
    c = Conn(fail_pid=True, fail_unlock=True)
    with pytest.raises(RuntimeError, match="pid lookup failed"):
        with distributed_mirror_lock(Engine(c), "mirror"):
            pass
    assert c.invalidates == 1 and c.rollbacks == 1
