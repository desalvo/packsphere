"""Session-scoped shared writer locks coordinate with exclusive capture locks."""

from types import SimpleNamespace

import pytest

from packsphere.mirror_fencing import mirror_lock_key
from packsphere.writer_fencing import (
    WriterFenceBusy,
    coordinated_writer_lock,
    writer_lock_key,
)


class Connection:
    def __init__(self, *, acquired=True, held=True, released=True, pid=42):
        self.acquired, self.held, self.released = acquired, held, released
        self.pid = pid
        self.invalidated = False
        self.sql = []
        self.commits = 0

    def scalar(self, statement, params=None):
        sql = str(statement)
        self.sql.append(sql)
        if "pg_try_advisory_lock_shared" in sql:
            return self.acquired
        if "pg_advisory_unlock_shared" in sql:
            return self.released
        if "pg_backend_pid()" in sql and "pg_locks" not in sql:
            return self.pid
        if "pg_locks" in sql:
            return self.held
        raise AssertionError(sql)

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass

    def invalidate(self):
        self.invalidated = True


class Engine:
    def __init__(self, connection, dialect="postgresql"):
        self.dialect = SimpleNamespace(name=dialect)
        self.connection = connection

    def connect(self):
        class Context:
            def __enter__(inner):
                return self.connection

            def __exit__(inner, *_):
                return False

        return Context()


def test_shared_writer_lock_uses_capture_key_and_releases():
    connection = Connection()
    with coordinated_writer_lock(Engine(connection), "tenant-a") as check:
        check()
    assert writer_lock_key("tenant-a") == mirror_lock_key("coordinated-capture:tenant-a")
    assert any("pg_try_advisory_lock_shared" in q for q in connection.sql)
    assert any("pg_advisory_unlock_shared" in q for q in connection.sql)
    assert any("mode='ShareLock'" in q for q in connection.sql)
    assert connection.commits >= 5


def test_capture_exclusive_lock_rejects_writer():
    connection = Connection(acquired=False)
    with pytest.raises(WriterFenceBusy, match="capture is active"):
        with coordinated_writer_lock(Engine(connection), "tenant-a"):
            pytest.fail("must not enter writer critical section")
    assert not any("pg_advisory_unlock_shared" in q for q in connection.sql)


def test_lost_lock_invalidates_connection():
    connection = Connection(held=False)
    with pytest.raises(WriterFenceBusy, match="no longer held"):
        with coordinated_writer_lock(Engine(connection), "tenant-a"):
            pass
    assert connection.invalidated
    assert not any("pg_advisory_unlock_shared" in q for q in connection.sql)


def test_non_postgres_refused():
    with pytest.raises(WriterFenceBusy, match="PostgreSQL"):
        with coordinated_writer_lock(Engine(Connection(), "sqlite"), "tenant-a"):
            pass


@pytest.mark.parametrize("resource", ["", "  ", None, "x" * 201])
def test_invalid_resource_refused(resource):
    with pytest.raises(ValueError):
        writer_lock_key(resource)


def test_unlock_failure_invalidates_connection():
    connection = Connection(released=False)
    with pytest.raises(WriterFenceBusy, match="not owned"):
        with coordinated_writer_lock(Engine(connection), "tenant-a"):
            pass
    assert connection.invalidated
