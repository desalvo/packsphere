"""Cooperative PostgreSQL writer barrier for coordinated recovery captures.

All PackSphere write paths must opt in to this context for the resource being
captured. PostgreSQL shared advisory locks held by writers conflict with the
exclusive advisory lock held by coordinated_capture.capture. This protocol
cannot stop direct S3, POSIX or database writes from non-participating actors.
"""

from contextlib import contextmanager
import os

from sqlalchemy import text

from .mirror_fencing import mirror_lock_key


class WriterFenceBusy(RuntimeError):
    """A capture is active or a writer lock could not be certified."""


def writer_lock_key(resource):
    if not isinstance(resource, str) or not resource.strip() or len(resource) > 200:
        raise ValueError("A nonempty distributed resource identity is required")
    return mirror_lock_key("coordinated-capture:" + resource)


@contextmanager
def coordinated_writer_lock(engine, resource):
    """Hold a *shared* session advisory lock during a participating write.

    Acquisition is non-blocking. The writer must perform its entire mutation
    within this context. In particular, do not release the lock before DB
    commit, POSIX fsync, or S3 upload completion. Capture uses the exclusive
    form of the same PostgreSQL advisory key.
    """
    key = writer_lock_key(resource)
    if engine.dialect.name != "postgresql":
        raise WriterFenceBusy("Coordinated writer fencing requires PostgreSQL")
    with engine.connect() as connection:
        try:
            acquired = connection.scalar(text("SELECT pg_try_advisory_lock_shared(:key)"), {"key": key})
            connection.commit()
        except BaseException:
            connection.invalidate()
            raise
        if acquired is not True:
            raise WriterFenceBusy("A coordinated capture is active for this resource")
        try:
            pid = connection.scalar(text("SELECT pg_backend_pid()"))
            connection.commit()
        except BaseException:
            # The shared session lock was acquired already. Never return an
            # uncertain locked backend to the connection pool.
            connection.invalidate()
            raise

        def assert_writer_lock():
            try:
                current = connection.scalar(text("SELECT pg_backend_pid()"))
                connection.commit()
                if current != pid:
                    connection.invalidate()
                    raise WriterFenceBusy("Writer fencing session changed")
                held = connection.scalar(
                    text("""
                    SELECT EXISTS (
                      SELECT 1 FROM pg_locks
                      WHERE locktype='advisory' AND pid=pg_backend_pid()
                        AND mode='ShareLock'
                        AND classid=((CAST(:key AS bigint) >> 32) & 4294967295)::oid
                        AND objid=(CAST(:key AS bigint) & 4294967295)::oid
                        AND objsubid=1 AND granted
                    )"""),
                    {"key": key},
                )
                connection.commit()
                if held is not True:
                    connection.invalidate()
                    raise WriterFenceBusy("Writer advisory lock is no longer held")
            except WriterFenceBusy:
                raise
            except Exception as exc:
                connection.invalidate()
                raise WriterFenceBusy("Cannot verify writer fencing session") from exc

        try:
            assert_writer_lock()
            yield assert_writer_lock
            assert_writer_lock()
        finally:
            if not connection.invalidated:
                try:
                    released = connection.scalar(text("SELECT pg_advisory_unlock_shared(:key)"), {"key": key})
                    connection.commit()
                    if released is not True:
                        raise WriterFenceBusy("Writer lock was not owned at release")
                except BaseException:
                    try:
                        connection.rollback()
                    finally:
                        connection.invalidate()
                    raise


def guard_transaction(db, *, dry_run=False):
    """Fence one SQL-only worker transaction, including its commit or rollback.

    Use the *same* connection as the protected writes. Session-level barriers
    are still necessary for non-database side effects such as deleting a file.
    """
    resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
    if resource is None or dry_run:
        return
    key = writer_lock_key(resource)
    with db.no_autoflush:
        connection = db.connection()
        if connection.dialect.name != "postgresql" or getattr(
            connection.connection.driver_connection, "autocommit", False
        ):
            raise ValueError("Worker transaction fencing requires transactional PostgreSQL")
        acquired = connection.scalar(
            text("SELECT pg_try_advisory_xact_lock_shared(CAST(:key AS BIGINT))"), {"key": key}
        )
        if acquired is not True:
            raise WriterFenceBusy("A coordinated capture is active for this resource")


@contextmanager
def configured_writer(*, settings=None, dry_run=False):
    """Protect one filesystem mutation pass, disposing the separate lock session."""
    resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
    if resource is None or dry_run:
        yield lambda: None
        return
    writer_lock_key(resource)
    from .config import Settings
    from .db import make_engine

    engine = make_engine(settings if settings is not None else Settings())
    try:
        if engine.dialect.name != "postgresql":
            raise ValueError("Worker fencing requires PostgreSQL")
        with coordinated_writer_lock(engine, resource) as verify:
            yield verify
    finally:
        engine.dispose()
