"""Transactional storage admission and reservation lifecycle.

Use PostgreSQL for concurrent production workers. SQLite is supported for unit tests
and standalone installations, but cannot provide distributed advisory locking.
"""

from datetime import datetime, timedelta, timezone
import uuid
from sqlalchemy import select, func, text
from .db import StorageReservation, Tenant, User, Artifact


class ReservationError(ValueError):
    pass


def utcnow():
    return datetime.now(timezone.utc)


def _aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def lock_tenant(session, tenant_id):
    if session.bind.dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(:namespace,:tid)"), {"namespace": 62842, "tid": tenant_id})


def active(session, tenant_id, now=None):
    now = now or utcnow()
    return list(
        session.scalars(
            select(StorageReservation).where(
                StorageReservation.tenant_id == tenant_id,
                StorageReservation.state == "reserved",
                StorageReservation.expires_at > now,
            )
        )
    )


def reserve(
    session, tenant_id, user_id, amount, key, ttl_seconds=1800, *, used_bytes=None, user_used_bytes=None, now=None
):
    """Create or safely repeat an admission. Caller commits the transaction."""
    if not isinstance(amount, int) or isinstance(amount, bool) or not 1 <= amount <= 100 * 1024**3:
        raise ReservationError("Reservation size must be positive")
    if not isinstance(key, str) or not 1 <= len(key) <= 128 or any(ord(c) < 32 for c in key):
        raise ReservationError("Invalid idempotency key")
    if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not 30 <= ttl_seconds <= 86400:
        raise ReservationError("TTL must be between 30 seconds and 24 hours")
    now = now or utcnow()
    # Lock the user first, consistently across tenants, to serialize global
    # user quota checks among concurrent PostgreSQL workers.
    if user_id is not None and session.bind.dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(:namespace,:uid)"), {"namespace": 62843, "uid": user_id})
    lock_tenant(session, tenant_id)
    tenant = session.get(Tenant, tenant_id)
    user = session.get(User, user_id) if user_id is not None else None
    if tenant is None or (user_id is not None and user is None):
        raise ReservationError("Unknown tenant or user")
    prior = session.scalar(
        select(StorageReservation).where(
            StorageReservation.tenant_id == tenant_id, StorageReservation.idempotency_key == key
        )
    )
    if prior is not None:
        if prior.bytes_reserved != amount or prior.user_id != user_id:
            raise ReservationError("Idempotency key reused with different parameters")
        if prior.state == "reserved" and _aware(prior.expires_at) <= now:
            prior.state = "expired"
            session.flush()
            raise ReservationError("Reservation expired")
        return prior
    rows = active(session, tenant_id, now)
    if used_bytes is None:
        used_bytes = (
            session.scalar(select(func.coalesce(func.sum(Artifact.size), 0)).where(Artifact.tenant_id == tenant_id))
            or 0
        )
    if (
        tenant.quota_bytes is not None
        and used_bytes + sum(r.bytes_reserved for r in rows) + amount > tenant.quota_bytes
    ):
        raise ReservationError("Tenant quota exceeded")
    if user is not None and user.quota_bytes is not None:
        if user_used_bytes is None:
            user_used_bytes = (
                session.scalar(select(func.coalesce(func.sum(Artifact.size), 0)).where(Artifact.uploader_id == user_id))
                or 0
            )
        # User quotas are global: a reservation in another tenant consumes
        # the same user's capacity, even when tenant-level quotas differ.
        user_pending = (
            session.scalar(
                select(func.coalesce(func.sum(StorageReservation.bytes_reserved), 0)).where(
                    StorageReservation.user_id == user_id,
                    StorageReservation.state == "reserved",
                    StorageReservation.expires_at > now,
                )
            )
            or 0
        )
        if user_used_bytes + user_pending + amount > user.quota_bytes:
            raise ReservationError("User quota exceeded")
    row = StorageReservation(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        user_id=user_id,
        idempotency_key=key,
        bytes_reserved=amount,
        state="reserved",
        expires_at=now + timedelta(seconds=ttl_seconds),
    )
    session.add(row)
    session.flush()
    return row


def transition(session, rid, tenant_id, destination, *, now=None):
    if destination not in ("committed", "cancelled"):
        raise ReservationError("Invalid reservation transition")
    lock_tenant(session, tenant_id)
    row = session.get(StorageReservation, rid)
    if not row or row.tenant_id != tenant_id:
        raise ReservationError("Reservation not found")
    if row.state == destination:
        return row
    if row.state != "reserved":
        raise ReservationError("Reservation is terminal")
    if _aware(row.expires_at) <= (now or utcnow()):
        raise ReservationError("Reservation expired")
    row.state = destination
    session.flush()
    return row


def cleanup(session, *, tenant_id=None, now=None):
    now = now or utcnow()
    query = select(StorageReservation).where(
        StorageReservation.state == "reserved", StorageReservation.expires_at <= now
    )
    if tenant_id is not None:
        lock_tenant(session, tenant_id)
        query = query.where(StorageReservation.tenant_id == tenant_id)
    elif session.bind.dialect.name == "postgresql":
        # Acquire every affected tenant lock in stable order before updating.
        # Lock-free global cleanup could race with quota admission on a worker.
        tenant_ids = session.scalars(
            select(StorageReservation.tenant_id)
            .where(StorageReservation.state == "reserved", StorageReservation.expires_at <= now)
            .distinct()
            .order_by(StorageReservation.tenant_id)
        ).all()
        for tid in tenant_ids:
            lock_tenant(session, tid)
    rows = list(session.scalars(query))
    for row in rows:
        row.state = "expired"
    session.flush()
    return len(rows)


def stats(session, tenant_id, now=None):
    rows = active(session, tenant_id, now)
    return {"active_count": len(rows), "reserved_bytes": sum(r.bytes_reserved for r in rows)}
