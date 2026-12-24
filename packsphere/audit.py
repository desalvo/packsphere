"""PackSphere administrative audit trail: bounded retention and searchable security events."""

import csv
import io
import re
import ipaddress
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func, delete
from .db import AuditRecord, ServerOption

DEFAULT_DAYS = 365
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100
SENSITIVE = re.compile(r"(?i)(password|secret|token|authorization|credential|api[-_]?key)")
SAFE_SEGMENT = re.compile(r"^[a-zA-Z0-9_.-]+$")
MAX_EXPORT_ROWS = 10000
MAX_RESOURCE_LENGTH = 300


def option(db, key, default):
    row = db.get(ServerOption, key)
    if row is None:
        return default
    try:
        value = int(row.value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid stored audit option {key}") from exc
    if value < 1:
        raise ValueError(f"Invalid stored audit option {key}")
    return value


def configure(db, *, days=None, page_size=None, commit=True):
    updates = {}
    if days is not None:
        if type(days) is not int or not 1 <= days <= 36500:
            raise ValueError("Retention out of range")
        updates["audit_retention_days"] = days
    if page_size is not None:
        if type(page_size) is not int or not 1 <= page_size <= MAX_PAGE_SIZE:
            raise ValueError("Page size out of range")
        updates["audit_page_size"] = page_size
    for key, value in updates.items():
        current = db.get(ServerOption, key)
        if current:
            current.value = value
        else:
            db.add(ServerOption(key=key, value=value))
    if commit:
        db.commit()
    else:
        db.flush()
    return settings(db)


def settings(db):
    return {
        "retention_days": option(db, "audit_retention_days", DEFAULT_DAYS),
        "page_size": option(db, "audit_page_size", DEFAULT_PAGE_SIZE),
    }


def clean_resource(path):
    # Explicitly redact query strings, fragments and sensitive-looking path segments.
    # The HTTP middleware should pass route templates, but this guards direct callers too.
    raw = str(path).split("?", 1)[0].split("#", 1)[0]
    segments = raw.split("/")
    redacted = [("[redacted]" if SENSITIVE.search(seg) else seg) for seg in segments]
    return "/".join(redacted).replace("\x00", "")[:MAX_RESOURCE_LENGTH]


def validate_filters(*, action=None, outcome=None, q=None, since=None, until=None):
    if action is not None and (not isinstance(action, str) or len(action) > 80):
        raise ValueError("Action filter too long")
    if outcome is not None and outcome not in ("success", "denied", "failure"):
        raise ValueError("Invalid outcome filter")
    if q is not None and (not isinstance(q, str) or len(q) > 100):
        raise ValueError("Search query too long")
    for value in (since, until):
        if value is not None and (not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Timezone-aware audit filters required")
    if since is not None and until is not None and since > until:
        raise ValueError("Invalid date interval")


def normalized_ip(value):
    """Persist only syntactically valid IP addresses; never trust unparsed forwarded headers."""
    try:
        return str(ipaddress.ip_address(value)) if value else ""
    except (ValueError, TypeError):
        return ""


def preflight_resource(route_path: str) -> str:
    """Record only a route family before routing; never persist untrusted path IDs."""
    if route_path.startswith("/v2/"):
        return "/v2/{slug}/{project}/<resource>"
    if route_path.startswith("/api/tenants/"):
        return "/api/tenants/{slug}/<resource>"
    if route_path.startswith("/api/admin/"):
        return "/api/admin/<resource>"
    if route_path.startswith("/api/"):
        return "/api/<resource>"
    return "/api/<unmatched>"


def requires_durable_preflight(method: str, route_path: str) -> bool:
    """Gate high-risk writes before dispatch; a failure cannot be ignored.

    This is an availability/intervention audit, not a transaction spanning
    the downstream business operation. See docs/AUDIT_FAIL_CLOSED_R134_EN.md.
    """
    if method.upper() not in ("POST", "PUT", "PATCH", "DELETE"):
        return False
    # Fail closed for every tenant-facing mutation, not just credential operations.
    # Login is intentionally excluded: failed authentication is audited separately.
    if route_path in ("/api/login", "/api/logout"):
        return False
    # Audit new API mutation routes by default, including routers added later.
    return route_path == "/api" or route_path.startswith(("/api/", "/v2/"))


def durable_preflight(db, *, method: str, resource: str, request_id: str) -> None:
    """Commit an immutable pre-dispatch audit intent or propagate the error."""
    if not requires_durable_preflight(method, resource):
        return
    event(
        db,
        actor_id=None,
        action="security.preflight",
        resource=resource,
        method=method,
        status_code=200,
        request_id=request_id,
    )


def event(
    db,
    *,
    actor_id,
    tenant_id=None,
    action,
    resource,
    method,
    status_code,
    ip_address=None,
    request_id=None,
    commit=True,
):
    record = AuditRecord(
        actor_id=actor_id,
        tenant_id=tenant_id,
        action=action[:80],
        resource=clean_resource(resource),
        method=method[:10],
        status_code=status_code,
        outcome="success" if status_code < 400 else "denied" if status_code in (401, 403) else "failure",
        ip_address=normalized_ip(ip_address),
        request_id=request_id or str(uuid.uuid4()),
        occurred_at=datetime.now(timezone.utc),
    )
    db.add(record)
    if commit:
        db.commit()
    else:
        db.flush()
    return record


def append_in_business_transaction(
    db, *, actor_id, tenant_id=None, action, resource, method, status_code, request_id=None
):
    """Append the business audit record without committing its database transaction.

    Call this with the *same* SQLAlchemy session that modified application rows,
    followed by a single caller-owned commit. A rollback then removes both changes.
    This is not a replacement for the separate durable pre-dispatch intent.
    """
    if not db.in_transaction():
        raise ValueError("An active business transaction is required")
    if type(status_code) is not int or not 100 <= status_code <= 599:
        raise ValueError("Invalid transactional audit HTTP status")
    if method not in ("POST", "PUT", "PATCH", "DELETE"):
        raise ValueError("Transactional audit requires a mutation method")
    return event(
        db,
        actor_id=actor_id,
        tenant_id=tenant_id,
        action=action,
        resource=resource,
        method=method,
        status_code=status_code,
        request_id=request_id,
        commit=False,
    )


def unresolved_intents(db, *, limit=100, before=None, after_id=0, through_id=None):
    """Find durable preflight intents without a matching outcome (read-only).

    A missing outcome is *uncertain*, never proof that the operation failed or
    did not mutate state. Restrict lookups to bounded windows for operations.
    """
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Audit reconciliation limit out of range")
    if before is not None and (not isinstance(before, datetime) or before.tzinfo is None or before.utcoffset() is None):
        raise ValueError("Timezone-aware cutoff required")
    if (
        type(after_id) is not int
        or after_id < 0
        or (through_id is not None and (type(through_id) is not int or through_id < 0))
    ):
        raise ValueError("Invalid audit reconciliation cursor")
    if through_id is None:
        through_id = db.scalar(select(func.max(AuditRecord.id))) or 0
    query_stmt = select(AuditRecord).where(
        AuditRecord.id > after_id,
        AuditRecord.id <= through_id,
        AuditRecord.action == "security.preflight",
        AuditRecord.request_id.like("%:intent"),
    )
    if before is not None:
        query_stmt = query_stmt.where(AuditRecord.occurred_at < before)
    # Inspect at most the requested number of unresolved records, not the
    # first N intents, which might all be resolved.
    outcome = AuditRecord.__table__.alias("outcome")
    from sqlalchemy import exists

    query_stmt = query_stmt.where(
        ~exists(
            select(1)
            .select_from(outcome)
            .where(outcome.c.request_id.in_([func.replace(AuditRecord.request_id, ":intent", ":outcome"),
                func.replace(AuditRecord.request_id, ":intent", ":review")]))
        )
    )
    query_stmt = query_stmt.order_by(AuditRecord.id).limit(limit + 1)
    return _unresolved_result(db, query_stmt, limit=limit, watermark=through_id, after_id=after_id)


def _unresolved_result(db, stmt, *, limit, watermark, after_id):
    rows = db.scalars(stmt).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    return {
        "status": "uncertain",
        "count": len(rows),
        "has_more": has_more,
        "watermark": watermark,
        "next_after_id": rows[-1].id if rows else after_id,
        "events": [
            {
                "id": row.id,
                "occurred_at": row.occurred_at.isoformat(),
                "resource": clean_resource(row.resource),
                "method": row.method,
                "request_id": row.request_id,
            }
            for row in rows
        ],
    }


def query(db, *, actor_id=None, tenant_id=None, action=None, outcome=None, q=None, since=None, until=None):
    validate_filters(action=action, outcome=outcome, q=q, since=since, until=until)
    stmt = select(AuditRecord)
    if actor_id is not None:
        stmt = stmt.where(AuditRecord.actor_id == actor_id)
    if tenant_id is not None:
        stmt = stmt.where(AuditRecord.tenant_id == tenant_id)
    if action:
        stmt = stmt.where(AuditRecord.action == action)
    if outcome:
        stmt = stmt.where(AuditRecord.outcome == outcome)
    if q:
        stmt = stmt.where(
            AuditRecord.resource.ilike(
                "%" + q.replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_") + "%", escape="\\"
            )
        )
    if since:
        stmt = stmt.where(AuditRecord.occurred_at >= since)
    if until:
        stmt = stmt.where(AuditRecord.occurred_at <= until)
    return stmt


def as_dict(row):
    return {
        "id": row.id,
        "occurred_at": row.occurred_at.isoformat(),
        "actor_id": row.actor_id,
        "tenant_id": row.tenant_id,
        "action": row.action,
        "resource": row.resource,
        "method": row.method,
        "status_code": row.status_code,
        "outcome": row.outcome,
        "ip_address": row.ip_address,
        "request_id": row.request_id,
    }


def page(db, stmt, *, page_number=1, page_size=None):
    size = option(db, "audit_page_size", DEFAULT_PAGE_SIZE) if page_size is None else page_size
    if (
        type(page_number) is not int
        or type(size) is not int
        or not 1 <= page_number <= 1000000
        or not 1 <= size <= MAX_PAGE_SIZE
    ):
        raise ValueError("Invalid pagination")
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditRecord.id.desc()).offset((page_number - 1) * size).limit(size)).all()
    return {
        "records": [as_dict(x) for x in rows],
        "total": total,
        "page": page_number,
        "page_size": size,
        "pages": (total + size - 1) // size,
    }


def export_csv(db, stmt, max_rows=10000):
    if type(max_rows) is not int or not 1 <= max_rows <= MAX_EXPORT_ROWS:
        raise ValueError("Invalid CSV export row limit")
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=[
            "id",
            "occurred_at",
            "actor_id",
            "tenant_id",
            "action",
            "resource",
            "method",
            "status_code",
            "outcome",
            "ip_address",
            "request_id",
        ],
    )
    writer.writeheader()
    for row in db.scalars(stmt.order_by(AuditRecord.id.desc()).limit(max_rows)):
        values = as_dict(row)
        # Prevent spreadsheet formula injection for user-derived fields.
        for k in ("resource", "action", "ip_address", "request_id", "method", "outcome"):
            if values[k] and values[k][0] in "=+-@\t\r":
                values[k] = "'" + values[k]
        writer.writerow(values)
    return buffer.getvalue()


def summary(db, stmt=None):
    stmt = stmt if stmt is not None else select(AuditRecord)
    rows = db.execute(
        select(AuditRecord.outcome, func.count())
        .where(AuditRecord.id.in_(stmt.with_only_columns(AuditRecord.id).order_by(None)))
        .group_by(AuditRecord.outcome)
    ).all()
    by_outcome = {"success": 0, "denied": 0, "failure": 0}
    by_outcome.update({k: v for k, v in rows})
    return {"total": sum(by_outcome.values()), "by_outcome": by_outcome}


def purge(db, *, dry_run=False, now=None, batch_size=500, before=None, keep_latest=None, commit=True):
    """Bounded deletion in chronological order; preview counts all eligible records.

    before: explicit exclusive datetime cutoff; keep_latest: retain N newest records.
    Neither changes the configured automatic retention period.
    """
    if before is not None and keep_latest is not None:
        raise ValueError("Specify a date or a record count, not both")
    if type(batch_size) is not int or not 1 <= batch_size <= 5000:
        raise ValueError("Invalid purge batch size")
    if keep_latest is not None and (type(keep_latest) is not int or not 0 <= keep_latest <= 10**9):
        raise ValueError("Invalid keep_latest value")
    now = now or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware current time required")
    if before is not None:
        if not isinstance(before, datetime) or before.tzinfo is None or before.utcoffset() is None:
            raise ValueError("Timezone-aware purge date required")
        cutoff = before.astimezone(timezone.utc)
        if cutoff > now:
            raise ValueError("Purge date cannot be in the future")
        filter_ids = select(AuditRecord.id).where(AuditRecord.occurred_at < cutoff)
        mode = "before_date"
    elif keep_latest is not None:
        retained = (
            select(AuditRecord.id).order_by(AuditRecord.occurred_at.desc(), AuditRecord.id.desc()).limit(keep_latest)
        )
        filter_ids = select(AuditRecord.id).where(AuditRecord.id.not_in(retained))
        cutoff = None
        mode = "keep_latest"
    else:
        cutoff = now - timedelta(days=option(db, "audit_retention_days", DEFAULT_DAYS))
        filter_ids = select(AuditRecord.id).where(AuditRecord.occurred_at < cutoff)
        mode = "retention"
    eligible = db.scalar(select(func.count()).select_from(filter_ids.subquery())) or 0
    ids = db.scalars(filter_ids.order_by(AuditRecord.id).limit(batch_size)).all()
    deleted = 0
    if ids and not dry_run:
        deleted = db.execute(delete(AuditRecord).where(AuditRecord.id.in_(ids))).rowcount
        if commit:
            db.commit()
        else:
            db.flush()
    return {
        "deleted": deleted,
        "eligible": eligible,
        "dry_run": dry_run,
        "cutoff": cutoff.isoformat() if cutoff else None,
        "mode": mode,
        "keep_latest": keep_latest,
        "remaining_eligible": eligible - deleted,
    }


def periodic_purge(factory, *, batches=20):
    removed = 0
    for _ in range(batches):
        with factory() as db:
            result = purge(db)
        removed += result["deleted"]
        if result["deleted"] < 500:
            break
    return removed
