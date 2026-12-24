"""Owner-controlled file lifecycle with logical quota release and delayed blob removal."""

from contextlib import contextmanager
from datetime import timedelta
import hashlib
import os
from pathlib import Path
import tempfile
import uuid

from fastapi import Depends, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from . import audit
from .accounts import enabled
from .artifact_reconcile import _inspect_object
from .db import (
    ApiCredential,
    Artifact,
    ArtifactTrash,
    LedgerEvent,
    Membership,
    PendingRepositoryPublish,
    PublicationIntent,
    RetiredTenant,
    Usage,
    User,
)
from .jobqueue import aware_utc, lease_now
from .mirror import MirrorError, load_config
from .publication_journal import begin, change_state
from .reservations import ReservationError, active, lock_tenant, lock_user, reserve, transition
from .storage import HASH, PosixStore, S3Store, StorageError, object_key
from .storage_integration import record_change
from .usage_metering import record

GRACE = timedelta(days=30)
ROOT = "/api/tenants/{slug}"
FILE_ROUTE = ROOT + "/artifacts/{name}"


class Purge(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    dry_run: bool = True
    limit: int = Field(default=100, ge=1, le=500)


class Retention(Purge):
    older_than_days: int = Field(ge=1, le=36500)


class Retirement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confirm_slug: str


def account_artifact_upload(db, item):
    """Existing SQLite schemas can recycle row IDs, even across tenants."""
    identity = str(item.id)
    if db.get_bind().dialect.name == "sqlite" and (
        db.scalar(select(Usage.id).filter_by(reference=f"upload:{identity}")) is not None
        or db.scalar(select(LedgerEvent.id).filter_by(event_key=f"artifact-upload:{identity}")) is not None
    ):
        identity += ":" + uuid.uuid4().hex
    db.add(Usage(tenant_id=item.tenant_id, kind="upload_bytes", bytes=item.size, reference=f"upload:{identity}"))
    record(db, item.tenant_id, f"artifact-upload:{identity}", "upload_bytes", item.size)


def _lock(db, tenant_id, uploader=None):
    if db.get_bind().dialect.name == "sqlite":
        if not db.connection().connection.driver_connection.in_transaction:
            db.execute(text("BEGIN IMMEDIATE"))
    lock_user(db, uploader)
    lock_tenant(db, tenant_id)
    if db.get(RetiredTenant, tenant_id):
        raise HTTPException(404, "Tenant not found")


def _owner(db, tenant_id, user):
    if not enabled(db, user.id):
        raise HTTPException(403, "Inactive account")
    role = db.scalar(select(Membership.role).filter_by(tenant_id=tenant_id, user_id=user.id))
    if not user.is_admin and role != "owner":
        raise HTTPException(403, "Tenant owner required")


def _audit(db, tenant_id, user, action, resource, method="POST"):
    audit.append_in_business_transaction(
        db,
        actor_id=user.id,
        tenant_id=tenant_id,
        action=action,
        resource=resource,
        method=method,
        status_code=200,
    )


def _conditional(db, tenant_id, name, if_match):
    if if_match is None:
        raise HTTPException(428, "If-Match requires the current SHA-256")
    item = db.scalar(
        select(Artifact).filter_by(tenant_id=tenant_id, name=name).execution_options(populate_existing=True)
    )
    if item is None:
        raise HTTPException(404, "Artifact unavailable")
    if if_match not in (item.sha256, f'"{item.sha256}"'):
        raise HTTPException(412, "Artifact changed")
    return item


def _archive(db, item, reason, now):
    trash = ArtifactTrash(
        id=uuid.uuid4().hex,
        tenant_id=item.tenant_id,
        uploader_id=item.uploader_id,
        name=item.name,
        sha256=item.sha256,
        size=item.size,
        visibility=item.visibility,
        reason=reason,
        deleted_at=now,
        purge_after=now + GRACE,
    )
    db.add(trash)
    db.delete(item)
    record_change(db, item.tenant_id, "artifact-remove:" + trash.id, -item.size)
    db.flush()
    return trash


def _public(entry):
    return {
        "id": entry.id,
        "name": entry.name,
        "sha256": entry.sha256,
        "size": entry.size,
        "visibility": entry.visibility,
        "reason": entry.reason,
        "deleted_at": aware_utc(entry.deleted_at),
        "purge_after": aware_utc(entry.purge_after),
    }


def _admit(db, tenant_id, owner, size, root):
    if not size:
        return
    try:
        row = reserve(db, tenant_id, owner, size, "lifecycle:" + uuid.uuid4().hex, storage_root=root)
        transition(db, row.id, tenant_id, "committed")
    except ReservationError as exc:
        raise HTTPException(413, str(exc)) from exc


@contextmanager
def _stage(file, directory, limit):
    if directory.is_symlink():
        raise HTTPException(409, "Unsafe tenant directory")
    directory.mkdir(exist_ok=True, parents=True)
    fd, filename = tempfile.mkstemp(dir=directory, prefix=".incoming-")
    digest = hashlib.sha256()
    size = 0
    try:
        with os.fdopen(fd, "wb") as stream:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, "Upload exceeds server limit")
                digest.update(chunk)
                stream.write(chunk)
            if not size:
                raise HTTPException(422, "Empty file")
            stream.flush()
            os.fsync(stream.fileno())
        yield Path(filename), size, digest.hexdigest()
    finally:
        Path(filename).unlink(missing_ok=True)


def _remove_object(store, entry):
    """Only expired, unreferenced tenant objects reach this function."""
    tenant_id, sha = entry.tenant_id, entry.sha256
    if not HASH.fullmatch(sha) or tenant_id <= 0:
        raise StorageError("Invalid stored object coordinates")
    if isinstance(store, S3Store):
        try:
            store.client.delete_object(Bucket=store.bucket, Key=object_key(tenant_id, sha))
        except Exception as exc:
            raise StorageError("S3 purge failed") from exc
    elif isinstance(store, PosixStore):
        try:
            fd = os.open(store.root / str(tenant_id), os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
        except FileNotFoundError:
            return
        try:
            try:
                size, checksum = _inspect_object(fd, sha, verify_hash=True)
            except FileNotFoundError:
                return  # A previous removal can survive a DB commit failure.
            if size != entry.size or checksum != sha:
                raise StorageError("Invalid expired object")
            os.unlink(sha, dir_fd=fd)
            os.fsync(fd)
        finally:
            os.close(fd)
    else:
        raise StorageError("Unsupported artifact backend")


def _purge(db, store, entry):
    tid, sha = entry.tenant_id, entry.sha256
    live = db.scalar(select(Artifact.id).filter_by(tenant_id=tid, sha256=sha).limit(1))
    other = db.scalar(
        select(ArtifactTrash.id).filter_by(tenant_id=tid, sha256=sha).where(ArtifactTrash.id != entry.id).limit(1)
    )
    if live is None and other is None:
        pending = db.scalar(
            select(PublicationIntent.id)
            .filter_by(tenant_id=tid, digest=sha, repository=None)
            .where(PublicationIntent.state.in_(["prepared", "stored"]))
            .limit(1)
        )
        if pending:
            raise HTTPException(409, "Resolve pending artifact publication before purge")
        try:
            _remove_object(store, entry)
        except (StorageError, ValueError, OSError) as exc:
            raise HTTPException(503, "Unable to safely remove expired object") from exc
    db.delete(entry)
    db.flush()


def _has_references(db, tenant, root):
    from .oci_lifecycle import tenant_has_objects

    tid = tenant.id
    if any(
        db.scalar(select(model).filter_by(tenant_id=tid).limit(1))
        for model in (Artifact, ArtifactTrash, PendingRepositoryPublish)
    ):
        return True
    if active(db, tid) or db.scalar(
        select(PublicationIntent.id)
        .filter_by(tenant_id=tid)
        .where(PublicationIntent.state.in_(["prepared", "stored"]))
        .limit(1)
    ):
        return True
    if tenant_has_objects(root, tid):
        return True
    for folder in (root / "repositories" / str(tid), root / str(tid)):
        if folder.parent.is_symlink() or folder.is_symlink() or (folder.exists() and any(folder.iterdir())):
            return True
    config = root / "mirrors" / "admin-mirrors.json"
    if config.parent.is_symlink() or config.is_symlink():
        return True
    if config.exists():
        try:
            return any(row.get("tenant_slug") == tenant.slug for row in load_config(config)["mirrors"])
        except (MirrorError, ValueError, OSError):
            return True
    return False


def install_file_lifecycle(app, db_dep, current_user, access, artifact_writer, artifact_store, store, limits):
    @app.delete(FILE_ROUTE)
    def remove_file(
        slug: str,
        name: str,
        if_match: str | None = Header(default=None),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        with artifact_writer(db) as verify:
            _lock(db, tenant.id)
            _owner(db, tenant.id, user)
            item = _conditional(db, tenant.id, name, if_match)
            entry = _archive(db, item, "deleted", lease_now(db))
            _audit(db, tenant.id, user, "tenant.artifact.delete", FILE_ROUTE, "DELETE")
            verify()
            db.commit()
            return _public(entry)

    @app.put(FILE_ROUTE)
    def replace_file(
        slug: str,
        name: str,
        file: UploadFile = File(...),
        if_match: str | None = Header(default=None),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        _owner(db, tenant.id, user)
        _conditional(db, tenant.id, name, if_match)
        with (
            artifact_writer(db) as verify,
            _stage(file, store / str(tenant.id), limits(db)["max_upload_bytes"]) as staged,
        ):
            source, size, sha = staged
            intent = begin(db, tenant.id, "artifact:" + uuid.uuid4().hex, sha, size)
            db.commit()
            try:
                _lock(db, tenant.id, user.id)
                _owner(db, tenant.id, user)
                item = _conditional(db, tenant.id, name, if_match)
                if size > limits(db)["max_upload_bytes"]:
                    raise HTTPException(413, "Upload exceeds server limit")
                if sha == item.sha256:
                    change_state(db, tenant.id, intent.id, "failed")
                    db.commit()
                    return {"name": name, "sha256": sha, "size": size, "visibility": item.visibility, "changed": False}
                previous = _archive(db, item, "replaced", lease_now(db))
                _admit(db, tenant.id, user.id, size, store)
            except HTTPException:
                db.rollback()
                change_state(db, tenant.id, intent.id, "failed")
                db.commit()
                raise
            verify()
            try:
                artifact_store.put(tenant.id, sha, source)
            except (OSError, StorageError) as exc:
                raise HTTPException(503, "Replacement storage unavailable") from exc
            item = Artifact(
                tenant_id=tenant.id,
                name=name,
                uploader_id=user.id,
                sha256=sha,
                size=size,
                visibility=previous.visibility,
            )
            db.add(item)
            db.flush()
            account_artifact_upload(db, item)
            change_state(db, tenant.id, intent.id, "stored")
            change_state(db, tenant.id, intent.id, "committed")
            _audit(db, tenant.id, user, "tenant.artifact.replace", FILE_ROUTE, "PUT")
            verify()
            db.commit()
            return {
                "name": name,
                "sha256": sha,
                "size": size,
                "visibility": item.visibility,
                "changed": True,
                "trash_id": previous.id,
            }

    @app.get(ROOT + "/trash")
    def list_trash(
        slug: str,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        _owner(db, tenant.id, user)
        entries = (
            select(ArtifactTrash)
            .filter_by(tenant_id=tenant.id)
            .order_by(ArtifactTrash.deleted_at.desc(), ArtifactTrash.id)
        )
        return [_public(row) for row in db.scalars(entries)]

    @app.post(ROOT + "/trash/{entry_id}/restore")
    def restore_file(
        slug: str,
        entry_id: str,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        _owner(db, tenant.id, user)
        with artifact_writer(db) as verify:
            query = select(ArtifactTrash).filter_by(tenant_id=tenant.id, id=entry_id)
            source = db.scalar(query)
            if not source:
                raise HTTPException(404, "Trash entry unavailable")
            uploader_id = source.uploader_id
            _lock(db, tenant.id, uploader_id)
            _owner(db, tenant.id, user)
            entry = db.scalar(query.execution_options(populate_existing=True))
            if not entry or entry.uploader_id != uploader_id:
                raise HTTPException(404, "Trash entry unavailable")
            if aware_utc(entry.purge_after) <= lease_now(db):
                raise HTTPException(410, "Recovery period expired")
            if db.scalar(select(Artifact.id).filter_by(tenant_id=tenant.id, name=entry.name)):
                raise HTTPException(409, "Artifact name already in use")
            _admit(db, tenant.id, entry.uploader_id, entry.size, store)
            if (store / str(tenant.id)).is_symlink():
                raise HTTPException(409, "Unsafe tenant directory")
            try:
                with artifact_store.materialize(tenant.id, entry.sha256) as path:
                    if path.stat().st_size != entry.size:
                        raise StorageError("Artifact size mismatch")
            except (StorageError, ValueError, OSError) as exc:
                raise HTTPException(409, "Stored artifact unavailable or damaged") from exc
            item = Artifact(
                tenant_id=tenant.id,
                name=entry.name,
                sha256=entry.sha256,
                size=entry.size,
                uploader_id=entry.uploader_id,
                visibility=entry.visibility,
            )
            db.add(item)
            db.delete(entry)
            record_change(db, tenant.id, "artifact-restore:" + entry.id, item.size)
            _audit(db, tenant.id, user, "tenant.artifact.restore", ROOT + "/trash/{entry_id}/restore")
            verify()
            db.commit()
            return {"name": item.name, "sha256": item.sha256, "size": item.size, "visibility": item.visibility}

    @app.post(ROOT + "/retention")
    def retain_files(
        slug: str,
        data: Retention,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        with artifact_writer(db) as verify:
            _lock(db, tenant.id)
            _owner(db, tenant.id, user)
            now = lease_now(db)
            query = (
                select(Artifact)
                .filter_by(tenant_id=tenant.id)
                .where(Artifact.created_at <= now - timedelta(days=data.older_than_days))
                .order_by(Artifact.created_at, Artifact.id)
                .limit(data.limit + 1)
            )
            rows = list(db.scalars(query))
            if not data.dry_run:
                for row in rows[: data.limit]:
                    _archive(db, row, "retention", now)
                _audit(db, tenant.id, user, "tenant.artifact.retention", ROOT + "/retention")
                verify()
                db.commit()
            matched = min(data.limit, len(rows))
            return {
                "matched": matched,
                "removed": 0 if data.dry_run else matched,
                "truncated": len(rows) > data.limit,
                "dry_run": data.dry_run,
            }

    @app.post(ROOT + "/trash/purge")
    def purge_files(
        slug: str,
        data: Purge,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        with artifact_writer(db) as verify:
            _lock(db, tenant.id)
            _owner(db, tenant.id, user)
            query = (
                select(ArtifactTrash)
                .filter_by(tenant_id=tenant.id)
                .where(ArtifactTrash.purge_after <= lease_now(db))
                .order_by(ArtifactTrash.purge_after, ArtifactTrash.id)
                .limit(data.limit + 1)
            )
            rows = list(db.scalars(query))
            if not data.dry_run:
                _audit(db, tenant.id, user, "tenant.artifact.purge", ROOT + "/trash/purge")
                for row in rows[: data.limit]:
                    verify()
                    _purge(db, artifact_store, row)
                verify()
                db.commit()
            matched = min(data.limit, len(rows))
            return {
                "matched": matched,
                "purged": 0 if data.dry_run else matched,
                "truncated": len(rows) > data.limit,
                "dry_run": data.dry_run,
            }

    @app.post(ROOT + "/retire")
    def retire_tenant(
        slug: str,
        data: Retirement,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .oci_lifecycle import tenant_filesystem_lock

        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        if slug == "default" or data.confirm_slug != slug:
            raise HTTPException(409, "Protected tenant or incorrect confirmation")
        tenant = access(db, slug, user, write=True)
        with artifact_writer(db) as verify, tenant_filesystem_lock(store, tenant.id):
            _lock(db, tenant.id)
            _owner(db, tenant.id, user)
            if _has_references(db, tenant, store):
                raise HTTPException(409, "Tenant still has data, retained files, mirrors or pending work")
            db.execute(update(ApiCredential).where(ApiCredential.tenant_id == tenant.id).values(revoked=True))
            db.add(RetiredTenant(tenant_id=tenant.id, actor_id=user.id, retired_at=lease_now(db)))
            _audit(db, tenant.id, user, "tenant.retire", ROOT + "/retire")
            verify()
            db.commit()
            return {"slug": slug, "retired": True}
