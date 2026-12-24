"""Opt-in integration of managed logical occupancy for complete UTC hours.

Start at the next UTC boundary, with a physical/logical baseline and no
retrospective extrapolation. Each upload's DB observation and ledger pair
commit together. Each hourly ledger, outbox, consumed changes, cursor and
sub-byte-hour carry also commit together. Unsupported inventory drift blocks
settlement until the discrepancy is resolved.
"""

from datetime import timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select

from .db import LedgerEvent, RetiredTenant, StorageClock, StorageDelta, Tenant
from .jobqueue import aware_utc, lease_now
from .reservations import lock_tenant
from .storage_metering import storage_bytes
from .usage_metering import record
from .writer_fencing import guard_transaction

_HOUR = timedelta(hours=1)
_US = timedelta(microseconds=1)
_HOUR_US = _HOUR // _US


def record_change(db, tenant_id, key, delta):
    """Stage a signed logical byte change under the caller's tenant lock.

    The caller must commit its business mutation and this change together and
    provide replay protection after the worker consumes the delta.
    """
    if type(tenant_id) is not int or tenant_id <= 0 or type(delta) is not int or abs(delta) >= 2**63:
        raise ValueError("Invalid storage change")
    if not isinstance(key, str) or not 1 <= len(key) <= 143:
        raise ValueError("Invalid storage change key")
    if delta == 0 or db.get(StorageClock, tenant_id, with_for_update=True) is None:
        return False
    existing = db.get(StorageDelta, key)
    if existing is not None:
        if (existing.tenant_id, existing.byte_count) != (tenant_id, delta):
            raise ValueError("Storage change identity collision")
        return False
    db.add(StorageDelta(event_key=key, tenant_id=tenant_id, observed_at=lease_now(db), byte_count=delta))
    return True


def _hour(db):
    return lease_now(db).astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)


def _integrate(db, root, tenant_id, *, dry_run, max_hours):
    guard_transaction(db, dry_run=dry_run)
    lock_tenant(db, tenant_id)
    clock = db.get(StorageClock, tenant_id, with_for_update=not dry_run)
    now = _hour(db)
    retired = db.get(RetiredTenant, tenant_id)
    if retired is not None:
        if clock is None:
            return 0, 0, 0
        # Settle the last partial occupancy period once the UTC hour closes.
        end = aware_utc(retired.retired_at).replace(minute=0, second=0, microsecond=0) + _HOUR
        now = min(now, end)
    if clock is None:
        baseline = storage_bytes(db, root, tenant_id)
        if not dry_run:
            db.add(StorageClock(tenant_id=tenant_id, next_hour=now + _HOUR, byte_count=baseline, remainder=0))
        return 1, 0, 0

    cursor = aware_utc(clock.next_hour)
    count, remainder = clock.byte_count, clock.remainder
    if count < 0 or not 0 <= remainder < _HOUR_US or cursor.minute or cursor.second or cursor.microsecond:
        raise ValueError("Invalid storage integration cursor")
    if cursor >= now:
        return 0, 0, 0
    outstanding = db.scalar(select(func.sum(StorageDelta.byte_count)).where(StorageDelta.tenant_id == tenant_id)) or 0
    if count + outstanding != storage_bytes(db, root, tenant_id):
        raise ValueError(f"Untracked storage change for tenant {tenant_id}, integration suspended")
    hours = min(max_hours, (now - cursor) // _HOUR)
    for index in range(hours):
        stop = cursor + _HOUR
        integral = count * _HOUR_US + remainder
        changes = select(StorageDelta).where(StorageDelta.tenant_id == tenant_id, StorageDelta.observed_at < stop)
        if dry_run and index:
            # Preview leaves old deltas in place, so skip already simulated hours.
            changes = changes.where(StorageDelta.observed_at >= cursor)
        # Multiple signed changes can share a timestamp. Apply additions first.
        changes = changes.order_by(StorageDelta.observed_at, StorageDelta.byte_count.desc(), StorageDelta.event_key)
        for delta in db.scalars(changes.execution_options(yield_per=256)):
            if count + delta.byte_count < 0:
                raise ValueError("Storage changes yield negative occupancy")
            # A change made in the enrollment hour contributes the whole first
            # complete hour. A change at stop belongs only to the next hour.
            duration = stop - max(cursor, aware_utc(delta.observed_at))
            integral += delta.byte_count * (duration // _US)
            count += delta.byte_count
            if not dry_run:
                db.delete(delta)
        quantity, remainder = divmod(integral, _HOUR_US)
        key = f"storage-hour:{tenant_id}:{cursor:%Y%m%d%H}"
        if db.scalar(select(LedgerEvent.id).where(LedgerEvent.event_key == key)) is not None:
            raise ValueError("Hourly storage identity already used outside the integration cursor")
        if not dry_run:
            record(db, tenant_id, key, "storage_byte_hours", quantity)
            clock.next_hour, clock.byte_count, clock.remainder = stop, count, remainder
            db.flush()
        cursor = stop
    return 0, hours, int(cursor < now)


def sample_integrated(factory, root, *, limit=1000, dry_run=False, max_hours=168):
    """Bound catch-up per tenant. A failed tenant pass leaves its cursor unchanged."""
    if type(limit) is not int or not 1 <= limit <= 10000 or type(dry_run) is not bool:
        raise ValueError("Invalid storage integration page")
    if type(max_hours) is not int or not 1 <= max_hours <= 168:
        raise ValueError("Invalid catch-up limit")
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Storage root unavailable")
    result = dict(mode="integrated", dry_run=dry_run, scanned=0, enrolled=0, hours=0, backlogged=0)
    with factory() as db:
        watermark = db.scalar(select(func.max(Tenant.id))) or 0
    after = 0
    while after < watermark:
        with factory() as db:
            ids = list(
                db.scalars(
                    select(Tenant.id).where(Tenant.id > after, Tenant.id <= watermark).order_by(Tenant.id).limit(limit)
                )
            )
        if not ids:
            break
        for tenant_id in ids:
            with factory.begin() as db:
                enrolled, hours, backlogged = _integrate(db, root, tenant_id, dry_run=dry_run, max_hours=max_hours)
            result["scanned"] += 1
            result["enrolled"] += enrolled
            result["hours"] += hours
            result["backlogged"] += backlogged
        after = ids[-1]
    return result
