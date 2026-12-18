"""Conservative PostgreSQL publication barrier for cooperative mirror writers.

A PostgreSQL row lock serializes publishers sharing the same job. Lease ownership
is verified before *and* after the filesystem critical section. This is NOT a
physical filesystem fencing token: an isolated writer can still have completed
an external operation and must be reconciled before another writer proceeds.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import secrets
from .mirror_fencing import mirror_lock_key
from sqlalchemy import select, text
from .db import GlobalJob


class PublicationLeaseLost(RuntimeError):
    """The writer cannot claim a successful fenced publication."""


def _assert_owned(job, token):
    expiry = job.lease_until if job else None
    if (
        not job
        or job.status != "running"
        or not expiry
        or expiry.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)
        or not token
        or not secrets.compare_digest(job.lease_token or "", token)
    ):
        raise PublicationLeaseLost("Mirror job lease is not currently owned")


@contextmanager
def mirror_publication_barrier(factory, job_id, token, mirror_name=None):
    """Hold a PostgreSQL row lock across the pointer swap and validate on exit.

    Caller must treat a failure on exit as an *uncertain publication*, never
    automatically roll back a swapped CURRENT pointer or delete its snapshot.
    """
    with factory() as db:
        if db.bind.dialect.name != "postgresql":
            raise PublicationLeaseLost("PostgreSQL is required for distributed publication barrier")
        try:
            # Serialize publication itself across different jobs targeting one mirror.
            # Use a separate key namespace from the session-scoped mirror lock.
            # Otherwise a session lock on connection A deadlocks publication
            # barrier on connection B in the same worker.
            # Transaction-scoped advisory locks release on crash/disconnect; unlike
            # worker session locks they are tied to the commit boundary.
            if mirror_name is not None:
                if not isinstance(mirror_name, str) or not mirror_name or len(mirror_name) > 255:
                    raise PublicationLeaseLost("Invalid mirror resource identity")
                db.execute(
                    text("SELECT pg_advisory_xact_lock(:key)"), {"key": mirror_lock_key("publication:" + mirror_name)}
                )
            job = db.scalar(select(GlobalJob).where(GlobalJob.id == job_id).with_for_update())
            _assert_owned(job, token)
            # Explicit round-trip: reject invalidated or disconnected sessions.
            db.execute(text("SELECT 1"))
            yield
            # The pointer may now be visible. Never claim success if the lease
            # expired during a slow fsync or the PostgreSQL connection was lost.
            db.execute(text("SELECT 1"))
            db.refresh(job)
            _assert_owned(job, token)
            db.commit()
        except BaseException:
            db.rollback()
            raise
