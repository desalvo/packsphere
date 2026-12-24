"""Operations bounded by the same admission lock as background queue workers."""

from contextlib import contextmanager
import hashlib
import secrets
import shutil
import threading
from datetime import timedelta

from fastapi import Depends, HTTPException, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, aliased

from .audit import append_in_business_transaction
from .backups import read_file
from .db import AuditRecord, BackupRecord, GlobalJob, OutboxEvent, ServerOption, User
from .jobqueue import (
    job_event,
    DEFAULT_LEASE_SECONDS,
    admission_lock,
    configured_concurrency,
    finish,
    lease_now,
    recover_expired,
    renew,
)


@contextmanager
def immediate(factory, default_limit, kind, owner_id=None):
    """Account for direct work without letting an expired request enter the worker queue."""
    token = secrets.token_hex(24)
    with factory.begin() as db:
        admission_lock(db)
        now = lease_now(db)
        recover_expired(db, now)
        limit = configured_concurrency(db.get(ServerOption, "max_concurrent_jobs"), default_limit)
        if db.scalar(select(func.count()).select_from(GlobalJob).where(GlobalJob.status == "running")) >= limit:
            raise HTTPException(429, "Global job limit reached", headers={"Retry-After": "5"})
        job = GlobalJob(
            kind="direct." + kind,
            owner_id=owner_id,
            status="running",
            attempts=1,
            payload="{}",
            lease_token=token,
            started_at=now,
            lease_until=now + timedelta(seconds=DEFAULT_LEASE_SECONDS),
        )
        db.add(job)
        db.flush()
        job_id = job.id
        job_event(db, job, "direct", 200)

    stop = threading.Event()
    lost = threading.Event()

    def heartbeat():
        while not stop.wait(DEFAULT_LEASE_SECONDS // 4):
            try:
                with factory() as db:
                    if renew(db, job_id, token=token):
                        continue
            except Exception:
                lost.set()
                return
            lost.set()
            return

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    success = False
    try:
        yield job_id
        success = True
    finally:
        stop.set()
        thread.join(timeout=5)
        valid = not (thread.is_alive() or lost.is_set())
        with factory() as db:
            done = finish(
                db,
                job_id,
                success=success and valid,
                error=None if success and valid else "Direct operation failed or lease lost",
                token=token,
            )
        if success and not (done and valid):
            raise HTTPException(503, "Operation outcome needs reconciliation")


def missing_outcomes(db, age=300):
    """Return old intents without a matched outcome or a reviewed decision."""
    end = aliased(AuditRecord)
    base = func.replace(AuditRecord.request_id, ":intent", "")
    return select(AuditRecord).where(
        AuditRecord.action == "security.preflight",
        AuditRecord.request_id.like("%:intent"),
        AuditRecord.occurred_at <= lease_now(db) - timedelta(seconds=age),
        ~select(end.id)
        .where(end.request_id.in_([base + ":outcome", base + ":review"]))
        .correlate(AuditRecord)
        .exists(),
    )


def measure(db, store):
    def counts(col, keys):
        result = dict.fromkeys(keys, 0)
        result.update(dict(db.execute(select(col, func.count()).group_by(col)).all()))
        return result

    jobs = counts(GlobalJob.status, ["queued", "running", "failed", "completed", "cancelled", "acknowledged"])
    jobs["expired"] = db.scalar(
        select(func.count(GlobalJob.id)).where(GlobalJob.status == "running", GlobalJob.lease_until <= lease_now(db))
    )
    backups = counts(BackupRecord.state, ["ready", "failed"])
    outbox = {
        "pending": db.scalar(
            select(func.count(OutboxEvent.id)).where(
                OutboxEvent.delivered.is_(False), OutboxEvent.dead_letter.is_(False)
            )
        ),
        "dead_letter": db.scalar(select(func.count(OutboxEvent.id)).where(OutboxEvent.dead_letter.is_(True))),
    }
    usage = shutil.disk_usage(store)
    audit = {"unresolved": db.scalar(select(func.count()).select_from(missing_outcomes(db).subquery()))}
    indicators = {
        "failed_jobs": jobs["failed"],
        "expired_jobs": jobs["expired"],
        "dead_letter": outbox["dead_letter"],
        "low_space": usage.free * 10 < usage.total,
        "failed_backups": backups["failed"],
        "audit_incomplete": audit["unresolved"],
    }
    alerts = [name for name, active in indicators.items() if active]
    return {
        "jobs": jobs,
        "backups": backups,
        "outbox": outbox,
        "disk": {"total_bytes": usage.total, "free_bytes": usage.free},
        "audit": audit,
        "alerts": alerts,
        "indicators": {key: bool(value) for key, value in indicators.items()},
    }


def install_operations(app, db_dep, current_user, require_admin, settings, factory, store):
    @app.get("/api/admin/metrics")
    def metrics(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        return measure(db, store)

    @app.get("/metrics", include_in_schema=False)
    def prometheus(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        values = measure(db, store)
        lines = []
        for group, keys in (
            ("jobs", ("completed", "queued", "running", "failed", "cancelled", "acknowledged", "expired")),
            ("backups", ("ready", "failed")),
            ("outbox", ("dead_letter", "pending")),
            ("audit", ("unresolved",)),
            ("disk", ("total_bytes", "free_bytes")),
        ):
            for key in keys:
                name = f"packsphere_{group}_{key}"
                lines.extend([f"# TYPE {name} gauge", f"{name} {values[group][key]}"])
        lines.append("# TYPE packsphere_alert_active gauge")
        for key, active in values["indicators"].items():
            lines.append(f'packsphere_alert_active{{alert="{key}"}} {int(active)}')
        return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    @app.get("/api/admin/backups/{backup_id}/verify")
    def verify_backup(backup_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        row = db.get(BackupRecord, backup_id)
        if not row or row.state != "ready":
            raise HTTPException(404, "Backup not found")
        with immediate(factory, settings.max_concurrent_jobs, "verify", user.id):
            try:
                with read_file(settings, row.filename) as path, path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                    size = path.stat().st_size
            except Exception as exc:
                raise HTTPException(503, "Backup unavailable") from exc
            if row.sha256 != digest or size != row.size:
                raise HTTPException(409, "Backup integrity verification failed")
            return {"verified": True, "size": size, "sha256": digest}

    @app.post("/api/admin/jobs/{job_id}/acknowledge")
    def acknowledge(job_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        """Clear an investigated direct failure without replaying it or claiming success."""
        require_admin(user)
        result = db.execute(
            update(GlobalJob)
            .where(GlobalJob.id == job_id, GlobalJob.kind.like("direct.%"), GlobalJob.status == "failed")
            .values(status="acknowledged")
        )
        if not result.rowcount:
            if db.get(GlobalJob, job_id) is None:
                raise HTTPException(404, "Job not found")
            raise HTTPException(409, "Only failed direct operations may be acknowledged")
        append_in_business_transaction(
            db,
            actor_id=user.id,
            action="admin.job.acknowledge",
            resource=f"/api/admin/jobs/{job_id}/acknowledge",
            method="POST",
            status_code=200,
        )
        db.commit()
        return {"id": job_id, "status": "acknowledged"}

    @app.post("/api/admin/jobs/{job_id}/cancel")
    def cancel(job_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        result = db.execute(
            update(GlobalJob)
            .where(GlobalJob.id == job_id, GlobalJob.status == "queued")
            .values(status="cancelled", finished_at=lease_now(db))
        )
        if not result.rowcount:
            if db.get(GlobalJob, job_id) is None:
                raise HTTPException(404, "Job not found")
            raise HTTPException(409, "Only queued jobs may be cancelled")
        append_in_business_transaction(
            db,
            actor_id=user.id,
            action="admin.job.cancel",
            resource=f"/api/admin/jobs/{job_id}/cancel",
            method="POST",
            status_code=200,
        )
        db.commit()
        return {"id": job_id, "status": "cancelled"}

    @app.get("/api/admin/audit/unresolved")
    def unresolved(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        return [
            {"id": row.id, "occurred_at": row.occurred_at, "resource": row.resource, "method": row.method}
            for row in db.scalars(missing_outcomes(db).order_by(AuditRecord.id).limit(100))
        ]

    @app.post("/api/admin/audit/unresolved/{event_id}/review")
    def review(event_id: int, decision: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        if decision not in ("applied", "aborted", "indeterminate"):
            raise HTTPException(422, "Unsupported review decision")
        row = db.scalar(missing_outcomes(db).where(AuditRecord.id == event_id).with_for_update())
        if row is None:
            raise HTTPException(409, "No unresolved intent")
        append_in_business_transaction(
            db,
            actor_id=user.id,
            action="audit.review." + decision,
            resource=row.resource,
            method="POST",
            status_code=200,
            request_id=row.request_id[:-7] + ":review",
        )
        db.commit()
        return {"reviewed": event_id, "decision": decision}
