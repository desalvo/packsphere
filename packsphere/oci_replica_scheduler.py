"""DB-coordinated periodic OCI replica admission (PostgreSQL deployments)."""

import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from sqlalchemy import select, text
from .db import GlobalJob
from .oci_replica import load_definition, ReplicaError, definition_digest

LOCK_ID = 78345729
logger = logging.getLogger(__name__)


def enqueue_due(db, root, *, now=None):
    """Schedule due replicas once, even when several schedulers run concurrently.

    PostgreSQL advisory transaction lock serializes decision and insertion.
    SQLite is intentionally unsupported for distributed scheduling.
    """
    if db.bind.dialect.name != "postgresql":
        return []
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Scheduler time must be timezone-aware")
    now = now.astimezone(timezone.utc)
    try:
        db.execute(text("SELECT pg_advisory_xact_lock(:lock)"), {"lock": LOCK_ID})
        directory = Path(root) / "oci-replicas"
        if directory.is_symlink() or not directory.is_dir():
            db.commit()
            return []
        # Load job history once for this scheduling pass. Previously every replica
        # triggered a complete database scan (N replicas x N jobs).
        last_by_name = {}
        jobs = db.scalars(select(GlobalJob).where(GlobalJob.kind == "oci_replica").order_by(GlobalJob.id.desc()))
        for job in jobs:
            try:
                payload = json.loads(job.payload)
            except (ValueError, TypeError):
                continue
            if not isinstance(payload, dict) or payload.get("dry_run"):
                continue
            name = payload.get("name")
            # Only canonical names can affect another replica's admission.
            from .oci_replica import _NAME_RE

            if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
                continue
            # History is newest-first: only the newest non-dry-run job determines
            # admission. An older queued job must not block a later completed one.
            last_by_name.setdefault(name, job)

        submitted = []
        for path in sorted(directory.glob("*.json")):
            try:
                definition = load_definition(root, path.stem)
            except (ReplicaError, OSError, ValueError, KeyError):
                continue
            interval = definition.get("interval_seconds")
            if interval is None:
                continue
            latest = last_by_name.get(path.stem)
            if latest is not None and latest.status in ("queued", "running"):
                continue
            # Unknown job states must not silently schedule duplicate work.
            if latest is not None and latest.status not in (
                "completed",
                "failed",
                "cancelled",
                "canceled",
                "succeeded",
                "success",
            ):
                logger.warning("OCI replica %s has unknown last job state; skipping", path.stem)
                continue
            if latest is not None and latest.created_at is not None:
                then = latest.created_at
                if then.tzinfo is None:
                    then = then.replace(tzinfo=timezone.utc)
                if now < then + timedelta(seconds=interval):
                    continue
            job = GlobalJob(
                kind="oci_replica",
                payload=json.dumps(
                    {
                        "name": path.stem,
                        "dry_run": False,
                        "scheduled": True,
                        "definition_sha256": definition_digest(definition),
                    }
                ),
                status="queued",
            )
            db.add(job)
            db.flush()
            submitted.append(job.id)
        db.commit()
        return submitted
    except Exception:
        # No partial scheduler admissions may survive a database or IO failure.
        # Rollback also releases the transaction-scoped PostgreSQL advisory lock.
        db.rollback()
        raise
