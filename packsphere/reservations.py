"""Transactional storage admission and reservation lifecycle.

Use PostgreSQL for concurrent production workers. SQLite is supported for unit tests
and standalone installations, but cannot provide distributed advisory locking.
"""

from datetime import datetime, timedelta, timezone
import uuid
from pathlib import Path
from sqlalchemy import select, func, text, null
from .db import StorageReservation, Tenant, User, Artifact, OCIUploadOwner, PublicationIntent
from .storage_accounting import storage_bytes
from .publication_journal import REPOSITORY, SHA


class ReservationError(ValueError):
    pass


def utcnow():
    return datetime.now(timezone.utc)


def _aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def lock_user(session, user_id):
    if user_id is not None and session.bind.dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(:namespace,:uid)"), {"namespace": 62843, "uid": user_id})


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


def user_storage_bytes(session, user_id, storage_root=None):
    """Logical files, plus one OCI charge per owned repository blob across all tenants.

    Read the ownership and journal state in one snapshot. A rename may survive a
    transaction rollback. Include such prepared blobs even before reconciliation.
    """
    total = int(session.scalar(select(func.sum(Artifact.size)).where(Artifact.uploader_id == user_id)) or 0)
    # Aggregate committed uploads on the server. UNION ALL keeps pending rows in
    # the same snapshot if a recovery worker commits during this statement.
    base = (
        select(PublicationIntent)
        .join(OCIUploadOwner, OCIUploadOwner.intent_id == PublicationIntent.id)
        .where(OCIUploadOwner.user_id == user_id)
    )
    committed = base.where(PublicationIntent.state == "committed").with_only_columns(
        func.coalesce(func.sum(PublicationIntent.size), 0).label("size"),
        null().label("tenant_id"),
        null().label("repository"),
        null().label("digest"),
    )
    pending = base.where(PublicationIntent.state != "committed").with_only_columns(
        PublicationIntent.size, PublicationIntent.tenant_id, PublicationIntent.repository, PublicationIntent.digest
    )
    for intent in session.execute(committed.union_all(pending).execution_options(yield_per=256)):
        if intent.tenant_id is None or storage_root is None:
            total += int(intent.size)
            continue
        if not REPOSITORY.fullmatch(intent.repository or "") or not SHA.fullmatch(intent.digest):
            raise ReservationError("Invalid pending OCI ownership")
        path = Path(storage_root)
        for part in ("oci", str(intent.tenant_id), *intent.repository.split("/"), "blobs", "sha256", intent.digest):
            path = path / part
            if path.is_symlink():
                raise ReservationError("Unsafe pending OCI ownership")
        if path.exists():
            total += int(intent.size)
    return total


def reserve(
    session,
    tenant_id,
    user_id,
    amount,
    key,
    ttl_seconds=1800,
    *,
    used_bytes=None,
    user_used_bytes=None,
    now=None,
    storage_root=None,
):
    """Create or safely repeat an admission. Caller commits the transaction."""
    if not isinstance(amount, int) or isinstance(amount, bool) or not 1 <= amount <= 100 * 1024**3:
        raise ReservationError("Reservation size must be positive")
    if not isinstance(key, str) or not 1 <= len(key) <= 128 or any(ord(c) < 32 for c in key):
        raise ReservationError("Invalid idempotency key")
    if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not 30 <= ttl_seconds <= 86400:
        raise ReservationError("TTL must be between 30 seconds and 24 hours")
    # All writers take locks in this order. A session may have cached the
    # tenant/user for authorization long before the preceding writer committed.
    lock_user(session, user_id)
    lock_tenant(session, tenant_id)
    now = now or utcnow()
    tenant = session.get(Tenant, tenant_id, populate_existing=True)
    user = session.get(User, user_id, populate_existing=True) if user_id is not None else None
    if tenant is None or (user_id is not None and user is None):
        raise ReservationError("Unknown tenant or user")
    prior = session.scalar(
        select(StorageReservation)
        .execution_options(populate_existing=True)
        .where(StorageReservation.tenant_id == tenant_id, StorageReservation.idempotency_key == key)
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
        used_bytes = storage_bytes(session, storage_root, tenant_id)
    if (
        tenant.quota_bytes is not None
        and used_bytes + sum(r.bytes_reserved for r in rows) + amount > tenant.quota_bytes
    ):
        raise ReservationError("Tenant quota exceeded")
    if user is not None and user.quota_bytes is not None:
        if user_used_bytes is None:
            user_used_bytes = user_storage_bytes(session, user_id, storage_root)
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
    row = session.get(StorageReservation, rid, populate_existing=True)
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
