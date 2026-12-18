"""Guard against ambiguous PostgreSQL session-lock acquisition."""

from contextlib import contextmanager
import pytest
from packsphere.mirror_fencing import distributed_mirror_lock, MirrorBusy


class Connection:
    invalidated = False

    def __init__(self, fail):
        self.fail = fail
        self.acquired = False
        self.invalidations = 0

    def scalar(self, statement, params=None):
        sql = str(statement)
        if "pg_try_advisory_lock" in sql:
            self.acquired = True
            if self.fail == "acquire":
                raise ConnectionError("lost acquire acknowledgement")
            return self.fail != "busy"
        if "pg_backend_pid()" in sql and "pg_locks" not in sql:
            return 100
        if "pg_locks" in sql:
            return True
        if "pg_advisory_unlock" in sql:
            return True
        raise AssertionError(sql)

    def commit(self):
        if self.fail == "commit" and self.acquired:
            raise ConnectionError("lost commit acknowledgement")

    def invalidate(self):
        self.invalidated = True
        self.invalidations += 1


class Engine:
    class dialect:
        name = "postgresql"

    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def connect(self):
        yield self.connection


@pytest.mark.parametrize("failure", ["acquire", "commit"])
def test_ambiguous_acquisition_invalidates_session(failure):
    conn = Connection(failure)
    with pytest.raises(ConnectionError):
        with distributed_mirror_lock(Engine(conn), "mirror"):
            pytest.fail("must not execute job")
    assert conn.invalidated and conn.invalidations == 1


def test_busy_session_is_not_invalidated():
    conn = Connection("busy")
    with pytest.raises(MirrorBusy, match="already running"):
        with distributed_mirror_lock(Engine(conn), "mirror"):
            pytest.fail("must not execute job")
    assert not conn.invalidated
