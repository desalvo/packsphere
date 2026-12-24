"""Idempotent hourly storage snapshots; these are not exact byte-hour integrals.

Managed runs observe the current UTC hour, never invent missed historical hours.
The legacy sample_hour API accepts explicitly supplied past hours for compatibility.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .config import Settings
from .db import LedgerEvent, RetiredTenant, StorageClock, Tenant, make_engine, session_factory
from .jobqueue import lease_now
from .storage_accounting import storage_bytes as storage_bytes
from .reservations import lock_tenant
from .usage_metering import record
from .writer_fencing import guard_transaction


def _existing_sample(db, tenant_id, key):
    row = db.scalar(select(LedgerEvent).where(LedgerEvent.event_key == key))
    if row is None:
        return False
    # Preserve the original observation on replay, but never hide corruption.
    record(db, tenant_id, key, "storage_byte_hours", row.quantity)
    return True


def sample_hour(
    db, root: Path, hour: datetime, *, limit=1000, after_tenant=0, dry_run=False, through_tenant=None
) -> dict:
    """Observe a bounded tenant page, atomically persisting each ledger/outbox pair.

    A failed page may contain committed earlier tenants; re-running safely skips
    and validates those observations. Historical timestamps are approximations.
    """
    if not isinstance(hour, datetime) or hour.tzinfo is None or hour.utcoffset() is None:
        raise ValueError("An aware timestamp is required")
    if (
        type(limit) is not int
        or not 1 <= limit <= 10000
        or type(after_tenant) is not int
        or after_tenant < 0
        or type(dry_run) is not bool
    ):
        raise ValueError("Invalid sampling page options")
    if through_tenant is not None and (type(through_tenant) is not int or through_tenant < 0):
        raise ValueError("Invalid tenant watermark")
    stamp = hour.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    if stamp > lease_now(db):
        raise ValueError("Cannot meter future storage hours")
    query = (
        select(Tenant.id)
        .outerjoin(RetiredTenant, RetiredTenant.tenant_id == Tenant.id)
        .where(Tenant.id > after_tenant, RetiredTenant.tenant_id.is_(None))
    )
    if through_tenant is not None:
        query = query.where(Tenant.id <= through_tenant)
    tenant_ids = list(db.scalars(query.order_by(Tenant.id).limit(limit + 1)))
    selected = tenant_ids[:limit]
    result = {
        "hour_utc": stamp.isoformat(),
        "recorded": 0,
        "already_recorded": 0,
        "would_record": 0,
        "scanned": len(selected),
        "dry_run": dry_run,
        "next_after_tenant": selected[-1] if len(tenant_ids) > limit else None,
    }
    for tenant_id in selected:
        key = f"storage-hour:{tenant_id}:{stamp:%Y%m%d%H}"
        try:
            if not dry_run:
                guard_transaction(db)
                lock_tenant(db, tenant_id)  # serialize with cooperative admissions
            if db.get(StorageClock, tenant_id) is not None:
                raise ValueError("Tenant enrolled in integrated storage metering, use the --integrated worker")
            if _existing_sample(db, tenant_id, key):
                result["already_recorded"] += 1
            elif dry_run:
                storage_bytes(db, root, tenant_id)  # validate the same inventory path
                result["would_record"] += 1
            else:
                total = storage_bytes(db, root, tenant_id)
                record(db, tenant_id, key, "storage_byte_hours", total)
                db.commit()
                result["recorded"] += 1
                continue
            if not dry_run:
                db.rollback()  # release the read/replay admission lock
        except IntegrityError:
            db.rollback()
            if not _existing_sample(db, tenant_id, key):
                raise
            result["already_recorded"] += 1
            db.rollback()
        except BaseException:
            db.rollback()
            raise
    return result


def sample_current_hour(factory, root, *, limit=1000, dry_run=False):
    """Visit all tenant pages using one pinned DB-authoritative UTC hour."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Storage root must be an existing non-symlink directory")
    with factory() as db:
        hour = lease_now(db).astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
        watermark = db.scalar(select(func.max(Tenant.id))) or 0
    total = {
        "hour_utc": hour.isoformat(),
        "recorded": 0,
        "already_recorded": 0,
        "would_record": 0,
        "scanned": 0,
        "pages": 0,
        "dry_run": dry_run,
        "approximate": True,
        "historical_backfill": False,
        "through_tenant": watermark,
    }
    after = 0
    while True:
        with factory() as db:
            page = sample_hour(
                db, root, hour, limit=limit, after_tenant=after, dry_run=dry_run, through_tenant=watermark
            )
        total["pages"] += 1
        for name in ("recorded", "already_recorded", "would_record", "scanned"):
            total[name] += page[name]
        if page["next_after_tenant"] is None:
            return total
        after = page["next_after_tenant"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Approximate hourly storage snapshots; not exact temporal billing")
    parser.add_argument("--hour", help="Explicit historical approximation; requires --allow-historical-approximation")
    parser.add_argument("--allow-historical-approximation", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--after-tenant", type=int, default=0, help="Cursor for explicit historical approximation pages"
    )
    parser.add_argument("--limit", type=int, default=1000, help="Tenant page size (1-10000)")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 10000:
        parser.error("limit must be 1-10000")
    if bool(args.hour) != args.allow_historical_approximation:
        parser.error("--hour and --allow-historical-approximation must be supplied together")
    if args.after_tenant < 0 or (args.after_tenant and not args.hour):
        parser.error("--after-tenant is a nonnegative cursor for --hour only")
    engine = None
    try:
        settings = Settings()
        engine = make_engine(settings)
        factory = session_factory(engine)
        root = Path(settings.storage_root).absolute()
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Storage root unavailable")
        if args.hour:
            hour = datetime.fromisoformat(args.hour.replace("Z", "+00:00"))
            with factory() as db:
                result = sample_hour(
                    db, root, hour, limit=args.limit, after_tenant=args.after_tenant, dry_run=args.dry_run
                )
            result.update(
                approximate=True,
                historical_backfill=False,
                warning="Current storage observed under an explicit historical label; not reconstructed history",
            )
        else:
            result = sample_current_hour(factory, root, limit=args.limit, dry_run=args.dry_run)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, RuntimeError, SQLAlchemyError):
        parser.exit(2, "Storage sampling failed; inspect protected service logs and database integrity\n")
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
