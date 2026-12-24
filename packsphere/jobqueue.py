"""Database-backed global queue with bounded admission and recoverable leases."""

import json
import secrets
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func, text
from .db import GlobalJob, ServerOption
from .audit import append_in_business_transaction

DEFAULT_LEASE_SECONDS = 3600
MAX_ATTEMPTS = 3
MAX_LEASE_SECONDS = 86400
MAX_CONCURRENT_JOBS = 128


def validate_lease_seconds(value):
    """Reject invalid lease durations before mutating or locking a job."""
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_LEASE_SECONDS:
        raise ValueError("lease_seconds must be an integer from 1 to 86400")
    return value


def validate_concurrency(value):
    """Refuse unsafe queue admission configuration instead of silently over-admitting."""
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_CONCURRENT_JOBS:
        raise ValueError("max_concurrent_jobs must be an integer from 1 to 128")
    return value


def configured_concurrency(option, default):
    if option is None:
        return validate_concurrency(default)
    raw = option.value
    return validate_concurrency(raw)


def utcnow():
    return datetime.now(timezone.utc)


def lease_now(db):
    """Use PostgreSQL's clock as the shared authority for HA lease decisions.

    CLOCK_TIMESTAMP (not transaction-scoped NOW()) matters when a transaction
    waited on a row lock. SQLite remains a single-node test/dev fallback.
    """
    if db.bind.dialect.name == "postgresql":
        value = db.scalar(text("SELECT clock_timestamp()"))
        if value is None:
            raise RuntimeError("PostgreSQL did not return a lease timestamp")
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    return utcnow()


def aware_utc(value):
    """Normalize database timestamps for comparisons across DB drivers."""
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def enqueue_in_transaction(db, kind, payload, owner_id=None):
    """Stage a queued job in the caller's business transaction.

    The caller owns commit/rollback, allowing a business change, audit event,
    and queued work to be committed (or rolled back) together. The resulting
    row ID is allocated by flush without exposing a job before commit.
    """
    if not db.in_transaction():
        raise ValueError("An active business transaction is required")
    if not isinstance(kind, str) or not kind or len(kind) > 80:
        raise ValueError("Invalid job kind")
    payload_json = json.dumps(payload, allow_nan=False, separators=(",", ":"))
    if len(payload_json.encode("utf-8")) > 65536:
        raise ValueError("Job payload exceeds 64 KiB")
    item = GlobalJob(kind=kind, payload=payload_json, owner_id=owner_id, status="queued")
    db.add(item)
    db.flush()
    return item.id


def enqueue(db, kind, payload, owner_id=None):
    """Legacy standalone enqueue, committing the newly queued job."""
    try:
        # SQLAlchemy autobegin permits a standalone enqueue to own its txn.
        if not db.in_transaction():
            db.begin()
        job_id = enqueue_in_transaction(db, kind, payload, owner_id)
        db.commit()
        return job_id
    except Exception:
        db.rollback()
        raise


def job_event(db, job, action, status):
    append_in_business_transaction(
        db,
        actor_id=None,
        resource=f"/queue/{job.id}/attempt/{job.attempts}",
        action="queue." + action,
        method="POST",
        status_code=status,
    )


def recover_expired(db, now=None):
    """Recover abandoned work while holding the admission lock in claim()."""
    now = now if now is not None else lease_now(db)
    stale = list(
        db.scalars(
            select(GlobalJob)
            .where(GlobalJob.status == "running", GlobalJob.lease_until <= now)
            .with_for_update(skip_locked=True)
        )
    )
    for job in stale:
        job.status = "failed" if job.attempts >= MAX_ATTEMPTS or job.kind.startswith("direct.") else "queued"
        job.last_error = "Worker lease expired"
        job_event(db, job, "expired", 503)
        job.lease_until = None
        job.lease_token = None
        if job.status == "failed":
            job.finished_at = now
        else:
            # A newly claimed attempt must not inherit completion metadata.
            job.finished_at = None
            job.started_at = None
    db.flush()
    return len(stale)


def admission_lock(db):
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(78345721)"))
    elif db.bind.dialect.name == "sqlite":
        db.execute(text("UPDATE global_jobs SET status=status WHERE 0"))


def claim(db, default_concurrency=4, lease_seconds=DEFAULT_LEASE_SECONDS):
    try:
        validate_lease_seconds(lease_seconds)
        try:
            validate_concurrency(default_concurrency)
        except ValueError:
            db.rollback()
            raise
        admission_lock(db)
        admission_now = lease_now(db)
        recover_expired(db, now=admission_now)
        option = db.get(ServerOption, "max_concurrent_jobs")
        try:
            limit = configured_concurrency(option, default_concurrency)
        except ValueError:
            db.rollback()  # release the PostgreSQL admission lock on invalid configuration
            raise
        running = db.scalar(select(func.count()).select_from(GlobalJob).where(GlobalJob.status == "running")) or 0
        if running >= limit:
            db.commit()
            return None
        # Reject already-exhausted queued records under the same admission lock.
        # This covers administrative requeues and legacy rows whose attempt count
        # was not checked during an earlier recovery. Never issue a fourth lease.
        exhausted = select(GlobalJob).where(GlobalJob.status == "queued", GlobalJob.attempts >= MAX_ATTEMPTS)
        if db.bind.dialect.name == "postgresql":
            exhausted = exhausted.with_for_update(skip_locked=True)
        for abandoned in db.scalars(exhausted):
            abandoned.status = "failed"
            abandoned.lease_token = None
            abandoned.lease_until = None
            abandoned.finished_at = admission_now
            abandoned.last_error = "Maximum attempts reached before claim"
            job_event(db, abandoned, "exhausted", 503)
        db.flush()
        stmt = select(GlobalJob).where(GlobalJob.status == "queued").order_by(GlobalJob.id).limit(1)
        if db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)
        job = db.scalar(stmt)
        if job:
            job.lease_token = secrets.token_hex(24)
            job.status = "running"
            claimed_at = lease_now(db)
            job.started_at = claimed_at
            job.finished_at = None
            job.lease_until = claimed_at + timedelta(seconds=lease_seconds)
            job.attempts = (job.attempts or 0) + 1
            job_event(db, job, "claim", 200)
        db.commit()
        if job:
            db.refresh(job)
        return job
    except Exception:
        db.rollback()
        raise


def renew(db, job_id, lease_seconds=DEFAULT_LEASE_SECONDS, *, token=None):
    try:
        validate_lease_seconds(lease_seconds)
        job = db.scalar(select(GlobalJob).where(GlobalJob.id == job_id).with_for_update())
        now = lease_now(db)
        if (
            not job
            or job.status != "running"
            or not job.lease_until
            or aware_utc(job.lease_until) <= now
            or not token
            or not secrets.compare_digest(job.lease_token or "", token)
        ):
            db.rollback()
            return False
        job.lease_until = now + timedelta(seconds=lease_seconds)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def finish(db, job_id, success=True, error=None, *, token=None):
    try:
        job = db.scalar(select(GlobalJob).where(GlobalJob.id == job_id).with_for_update())
        now = lease_now(db)
        if (
            not job
            or job.status != "running"
            or not job.lease_until
            or aware_utc(job.lease_until) <= now
            or not token
            or not secrets.compare_digest(job.lease_token or "", token)
        ):
            db.rollback()
            return False
        job.status = "completed" if success else "failed"
        job.last_error = str(error)[:500] if error else None
        job.lease_until = None
        job.lease_token = None
        job.finished_at = now
        job_event(db, job, job.status, 200 if success else 500)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
