"""Recover metering of *activated* APT/RPM publications under the repository lock.

The intent is durable before CURRENT changes. The next cooperative writer must
settle it before replacing CURRENT, including a rollback. A successful ledger /
outbox transaction also deletes the intent. No scan of historical snapshots can
distinguish staged or failed jobs from published ones, so none are inferred.
"""

import fcntl
import logging
import os
from pathlib import Path
import re
import stat

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .db import PendingRepositoryPublish as Pending
from .repositories import SAFE, PublishError, current_generation, verify_generation
from .usage_metering import record
from .writer_fencing import guard_transaction


def _pointer(base):
    if (base / "CURRENT").is_symlink() or (base / "generations").is_symlink():
        raise PublishError("Unsafe repository pointer")
    return current_generation(base)


def _settle(db, base, pending, *, dry_run=False):
    current = _pointer(base)
    if current == pending.generation:
        if (base / "generations" / current).is_symlink():
            raise PublishError("Unsafe repository generation")
        verify_generation(base, current)
        if not dry_run:
            record(db, pending.tenant_id, f"repository-publish:{pending.tenant_id}:{current}", "publish_jobs", 1)
        outcome = "activated"
    elif current == pending.previous:
        # A failed verification or a crash before atomic rename leaves the old pointer.
        outcome = "not_activated"
    else:
        raise PublishError("Repository pointer changed outside the publication protocol")
    if not dry_run:
        db.delete(pending)
        db.flush()
    return outcome


class PublishMeter:
    """All methods run inside the exclusive POSIX lock and the configured writer fence."""

    def __init__(self, db, tenant_id, on_success=None):
        self.db = db
        self.tenant_id = tenant_id
        self.on_success = on_success

    def prepare(self, base, generation=None):
        coordinates = "/".join(base.parts[-4:])
        pending = self.db.scalar(
            select(Pending).filter_by(tenant_id=self.tenant_id, coordinates=coordinates).with_for_update()
        )
        if pending is not None:
            _settle(self.db, base, pending)
        if generation is not None:
            if self.on_success is None:
                raise PublishError("Publication accounting callback required")
            self.pending = Pending(
                generation=generation, tenant_id=self.tenant_id, coordinates=coordinates, previous=_pointer(base)
            )
            self.db.add(self.pending)
        self.db.commit()

    def finish(self, result):
        if result["generation"] != self.pending.generation:
            raise PublishError("Unexpected generation after publication")
        try:
            self.db.delete(self.pending)
            self.on_success(result)
            self.db.commit()
        except SQLAlchemyError:
            # CURRENT is visible. Reporting HTTP failure would encourage another
            # publication of the same payload with a new billable generation.
            self.db.rollback()
            result["metering_pending"] = True
            logging.getLogger(__name__).error("Activated generation awaiting metering recovery")


def _safe_repository(root, pending):
    parts = pending.coordinates.split("/")
    if (
        len(parts) != 4
        or parts[1] not in ("apt", "rpm")
        or not all(SAFE.fullmatch(part) for part in parts)
        or pending.tenant_id < 1
        or not re.fullmatch("[a-f0-9]{32}", pending.generation)
    ):
        raise PublishError("Invalid pending publication")
    base = Path(root)
    for part in ("repositories", str(pending.tenant_id), *parts):
        base /= part
        if base.is_symlink() or not base.is_dir():
            raise PublishError("Unsafe or unavailable repository directory")
    return base


def reconcile_publishes(factory, root, *, dry_run=False, limit=1000):
    """Worker pass. Never create lock files or modify repository data on the read-only mount."""
    if type(limit) is not int or not 1 <= limit <= 10000 or type(dry_run) is not bool:
        raise ValueError("Invalid publish recovery options")
    counts = dict(activated=0, not_activated=0, busy=0, dry_run=dry_run)
    with factory() as db:
        rows = list(db.scalars(select(Pending).order_by(Pending.generation).limit(limit + 1)))
    counts["truncated"] = len(rows) > limit
    for row in rows[:limit]:
        base = _safe_repository(root, row)
        fd = os.open(base / ".publish.lock", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise PublishError("Unsafe repository lock")
            try:
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                counts["busy"] += 1
                continue
            with factory.begin() as db:
                guard_transaction(db, dry_run=dry_run)
                # A writer or another worker may have settled this row since the scan.
                current = db.get(Pending, row.generation, with_for_update=not dry_run)
                if current is None:
                    continue
                if (current.tenant_id, current.coordinates) != (row.tenant_id, row.coordinates):
                    raise PublishError("Publication identity changed during recovery")
                counts[_settle(db, base, current, dry_run=dry_run)] += 1
        finally:
            os.close(fd)
    return counts
