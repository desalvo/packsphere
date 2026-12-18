from contextlib import contextmanager
import pytest
from packsphere.mirror_fencing import distributed_mirror_lock, MirrorBusy


class Conn:
    invalidated = False

    def __init__(self, unlock=None, commit_failure=False, pid_failure=False):
        self.unlock = unlock
        self.commit_failure = commit_failure
        self.pid_failure = pid_failure
        self.invalidations = 0
        self.rollbacks = 0
        self.unlocks = 0

    def scalar(self, stmt, params=None):
        q = str(stmt)
        if "pg_try_advisory_lock" in q:
            return True
        if "pg_backend_pid()" in q and "pg_locks" not in q:
            if self.pid_failure:
                raise RuntimeError("pid unavailable")
            return 77
        if "pg_locks" in q:
            return True
        if "pg_advisory_unlock" in q:
            self.unlocks += 1
            if isinstance(self.unlock, Exception):
                raise self.unlock
            return True if self.unlock is None else self.unlock
        raise AssertionError(q)

    def commit(self):
        if self.commit_failure and self.unlocks:
            raise RuntimeError("commit unavailable")

    def rollback(self):
        self.rollbacks += 1

    def invalidate(self):
        self.invalidations += 1
        self.invalidated = True


class Engine:
    class dialect:
        name = "postgresql"

    def __init__(self, conn):
        self.conn = conn

    @contextmanager
    def connect(self):
        yield self.conn


@pytest.mark.parametrize("unlock", [False, RuntimeError("unlock unavailable")])
def test_release_failure_invalidates_session(unlock):
    conn = Conn(unlock=unlock)
    with pytest.raises((MirrorBusy, RuntimeError)):
        with distributed_mirror_lock(Engine(conn), "repo"):
            pass
    assert conn.invalidations == 1 and conn.rollbacks == 1


def test_commit_failure_after_unlock_invalidates_session():
    conn = Conn(commit_failure=True)
    with pytest.raises(RuntimeError, match="commit unavailable"):
        with distributed_mirror_lock(Engine(conn), "repo"):
            pass
    assert conn.invalidations == 1


def test_initial_cleanup_false_unlock_invalidates_session():
    conn = Conn(pid_failure=True, unlock=False)
    with pytest.raises(RuntimeError, match="pid unavailable"):
        with distributed_mirror_lock(Engine(conn), "repo"):
            pass
    assert conn.invalidations == 1


def test_normal_release_keeps_valid_session():
    conn = Conn()
    with distributed_mirror_lock(Engine(conn), "repo"):
        pass
    assert conn.invalidations == 0 and conn.unlocks == 1
