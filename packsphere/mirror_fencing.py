"""Database session advisory locks for cross-node mirror job exclusion.

PostgreSQL advisory lock survives individual transactions and remains held until
worker exits critical section or DB connection dies. Other database backends
cannot provide this guarantee and are refused in strict mode.
"""

import hashlib
from contextlib import contextmanager
from sqlalchemy import text


class MirrorBusy(RuntimeError):
    pass


def mirror_lock_key(name):
    digest = hashlib.sha256(("packsphere-mirror:" + name).encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


@contextmanager
def distributed_mirror_lock(engine, name, *, required=True):
    if engine.dialect.name != "postgresql":
        if required:
            raise MirrorBusy("Distributed mirror execution requires PostgreSQL")
        yield
        return
    with engine.connect() as connection:
        key = mirror_lock_key(name)
        # A failed acquire/commit may have acquired a session-scoped lock on
        # PostgreSQL even though the client never received the acknowledgement.
        # Never return such a session to the pool: disconnect it instead.
        try:
            acquired = connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key})
            connection.commit()
        except BaseException:
            connection.invalidate()
            raise
        if not acquired:
            raise MirrorBusy("Mirror already running on another worker")
        # Acquisition and backend identification are a single guarded lifecycle.
        # If the PID lookup fails, release the lock acquired above rather than
        # returning a pooled connection that still owns a session advisory lock.
        try:
            backend_pid = connection.scalar(text("SELECT pg_backend_pid()"))
            connection.commit()
        except BaseException:
            try:
                connection.rollback()
                if not connection.invalidated:
                    released = connection.scalar(text("SELECT pg_advisory_unlock(:key)"), {"key": key})
                    connection.commit()
                    if released is not True:
                        connection.invalidate()
            except Exception:
                connection.invalidate()
            raise

        def assert_lock_held():
            try:
                current_pid = connection.scalar(text("SELECT pg_backend_pid()"))
                connection.commit()
                if current_pid != backend_pid:
                    connection.invalidate()
                    raise MirrorBusy("PostgreSQL fencing session was replaced")
                # The session must still hold the exact advisory key (even if
                # a caller explicitly unlocked it on the same connection).
                held = connection.scalar(
                    text(
                        """
                    SELECT EXISTS (
                      SELECT 1 FROM pg_locks
                      WHERE locktype='advisory' AND pid=pg_backend_pid()
                        AND classid = ((:key::bigint >> 32) & 4294967295)::oid
                        AND objid = (:key::bigint & 4294967295)::oid
                        AND objsubid=1 AND granted
                    )
                """.replace(":key::bigint", "CAST(:key AS bigint)")
                    ),
                    {"key": key},
                )
                connection.commit()
                if not held:
                    connection.invalidate()
                    raise MirrorBusy("PostgreSQL advisory fencing lock was lost")
            except MirrorBusy:
                raise
            except Exception as exc:
                connection.invalidate()
                raise MirrorBusy("Cannot verify PostgreSQL fencing lock") from exc

        try:
            assert_lock_held()
            yield assert_lock_held
            assert_lock_held()
        finally:
            # A network failure may invalidate the session while the lock is
            # being checked. PostgreSQL releases session advisory locks when
            # that backend terminates. Do not attempt an unlock on a *new*
            # transparently reconnected backend: it would not own the lock.
            if not connection.invalidated:
                try:
                    released = connection.scalar(text("SELECT pg_advisory_unlock(:key)"), {"key": key})
                    connection.commit()
                    if released is not True:
                        raise MirrorBusy("PostgreSQL mirror lock was not owned at release")
                except Exception:
                    # An unlock/commit failure leaves the backend's lock state
                    # uncertain: never return this session to the connection pool.
                    try:
                        connection.rollback()
                    finally:
                        connection.invalidate()
                    raise
