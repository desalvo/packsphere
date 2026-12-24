"""Conservative OCI object lifecycle. All operations share the tenant publication lock."""

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

from fastapi import HTTPException
from sqlalchemy import select

from . import audit
from .db import OCIUploadOwner, PublicationIntent
from .oci_metering_key import oci_upload_key
from .oci_mirror_import import _MEDIA, _TAG, _NAME, _DIGEST, _strict_json_bytes
from .reservations import lock_tenant, lock_user

_HEX = re.compile("[0-9a-f]{64}")
_TX = re.compile("[0-9a-f]{32}")
_PATHS = {"tag": "tags", "manifest": "manifests/sha256", "blob": "blobs/sha256"}
_MAX_OBJECTS = 100000


def _safe_dir(path):
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise HTTPException(503, "Unsafe OCI repository directory")


def validate_directories(folder):
    for path in (
        folder,
        folder / "tags",
        folder / "uploads",
        folder / "manifests",
        folder / "blobs",
        folder / "manifests/sha256",
        folder / "blobs/sha256",
        folder / ".deleting",
        folder / ".grace",
    ):
        _safe_dir(path)


@contextmanager
def tenant_filesystem_lock(root, tenant_id):
    """Order before user and tenant DB locks, shared by retirement, blob writes and GC."""
    home = Path(root) / "oci" / str(tenant_id)
    _safe_dir(home.parent)
    _safe_dir(home)
    home.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(home / ".quota.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    except OSError as exc:
        raise HTTPException(503, "Unsafe quota lock") from exc
    with os.fdopen(fd, "r+b") as lock:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise HTTPException(503, "Unsafe OCI lock file")
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def tenant_has_objects(root, tenant_id):
    home = Path(root) / "oci" / str(tenant_id)
    if home.is_symlink() or home.parent.is_symlink():
        return True
    if not home.exists():
        return False

    def failed(exc):
        raise exc

    try:
        for directory, dirs, files in os.walk(home, onerror=failed):
            current = Path(directory)
            if any((current / d).is_symlink() for d in dirs):
                return True
            for name in files:
                if (current / name).is_symlink():
                    return True
                if current == home and name == ".quota.lock":
                    continue
                if current.parent.parent == home and current.name == "uploads" and name.endswith(".lock"):
                    continue
                if current.parent.parent == home and current.name == ".grace" and _HEX.fullmatch(name):
                    continue
                if current.parent == home and name == "visibility.json":
                    continue
                return True
    except OSError:
        return True
    return False


def projects(root, tenant_id):
    home = Path(root) / "oci" / str(tenant_id)
    _safe_dir(home.parent)
    _safe_dir(home)
    if not home.exists():
        return []
    return sorted(
        p.name
        for p in home.iterdir()
        if _NAME.fullmatch(p.name)
        and not p.is_symlink()
        and p.is_dir()
        and any((p / sub).is_dir() and not (p / sub).is_symlink() for sub in ("blobs", "manifests", "tags"))
    )


def _regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise HTTPException(503, "Unsafe OCI object")
    return info


def _objects(folder, kind):
    directory = folder / _PATHS[kind]
    if not directory.exists():
        return
    for i, path in enumerate(directory.iterdir()):
        if i >= _MAX_OBJECTS:
            raise HTTPException(413, "OCI inventory safety limit exceeded")
        if kind == "blob" and path.name.startswith(".upload-"):
            continue
        if not (_TAG if kind == "tag" else _HEX).fullmatch(path.name):
            raise HTTPException(503, "Unexpected OCI object name")
        yield path, _regular(path)


def _descriptor(value):
    if not (
        isinstance(value, dict)
        and isinstance(value.get("mediaType"), str)
        and isinstance(value.get("digest"), str)
        and _DIGEST.fullmatch(value["digest"])
        and type(value.get("size")) is int
        and value["size"] >= 0
    ):
        raise HTTPException(503, "Malformed stored OCI descriptor")
    return value["digest"]


class Inventory:
    """Every immutable manifest is a root, even if clients pull it only by digest."""

    def __init__(self, folder):
        validate_directories(folder)
        self.folder = folder
        self.manifests = {}
        self.blobs = {}
        self.tags = {}
        self.subjects = {}
        self.layers = {}
        self.dependencies = set()
        self.protected = set()
        for file, info in _objects(folder, "blob"):
            self.blobs["sha256:" + file.name] = info
        metadata_bytes = 0
        for file, info in _objects(folder, "manifest"):
            metadata_bytes += info.st_size
            if metadata_bytes > 64 * 1024**2:
                raise HTTPException(413, "OCI graph metadata exceeds 64 MiB")
            if info.st_size > 4 * 1024**2:
                raise HTTPException(503, "Excessive OCI manifest")
            raw = file.read_bytes()
            if hashlib.sha256(raw).hexdigest() != file.name:
                raise HTTPException(503, "Manifest checksum mismatch")
            try:
                doc = _strict_json_bytes(raw)
            except (ValueError, RecursionError) as exc:
                raise HTTPException(503, "Invalid stored OCI JSON") from exc
            if not isinstance(doc, dict) or doc.get("schemaVersion") != 2:
                raise HTTPException(503, "Invalid OCI schema")
            digest = "sha256:" + file.name
            media = doc.get(
                "mediaType",
                "application/vnd.oci.image.index.v1+json"
                if "manifests" in doc
                else "application/vnd.oci.image.manifest.v1+json",
            )
            if not isinstance(media, str) or media not in _MEDIA:
                raise HTTPException(503, "Invalid OCI media type")
            desc = {"digest": digest, "mediaType": media, "size": info.st_size}
            if doc.get("artifactType"):
                desc["artifactType"] = doc["artifactType"]
            elif isinstance(doc.get("config"), dict):
                desc["artifactType"] = doc["config"].get("mediaType")
            if "annotations" in doc:
                desc["annotations"] = doc["annotations"]
            self.manifests[digest] = desc
            if "subject" in doc:
                subject = _descriptor(doc["subject"])
                self.subjects.setdefault(subject, []).append(desc)
                # A subject is a weak link. Only tags and index children must resolve.
            if media.endswith(("index.v1+json", "manifest.list.v2+json")):
                refs = doc.get("manifests")
                if not isinstance(refs, list) or not refs:
                    raise HTTPException(503, "Invalid stored OCI index")
                self.dependencies.update(_descriptor(ref) for ref in refs)
            else:
                if not isinstance(doc.get("layers"), list):
                    raise HTTPException(503, "Invalid OCI layers")
                refs = [doc.get("config"), *doc["layers"]]
                self.layers[digest] = {_descriptor(d) for d in refs}
                self.protected.update(self.layers[digest])
                for child in refs:
                    stored = self.blobs.get(child["digest"])
                    if stored is None or stored.st_size != child["size"]:
                        raise HTTPException(503, "Incomplete OCI image")
        for file, info in _objects(folder, "tag"):
            if info.st_size > 128:
                raise HTTPException(503, "Excessive tag pointer")
            try:
                digest = file.read_text("ascii").strip()
            except UnicodeError as exc:
                raise HTTPException(503, "Invalid tag pointer") from exc
            if digest not in self.manifests:
                raise HTTPException(503, "Missing tagged manifest")
            self.tags[file.name] = digest
            self.dependencies.add(digest)
        if not self.dependencies.issubset(self.manifests):
            raise HTTPException(503, "Incomplete OCI graph")

    def summary(self):
        return {
            "tags": [{"tag": t, "digest": v} for t, v in sorted(self.tags.items())],
            "manifests": [self.manifests[k] for k in sorted(self.manifests)],
            "blob_count": len(self.blobs),
            "blob_bytes": sum(i.st_size for i in self.blobs.values()),
        }

    def candidates(self, grace_seconds):
        if not 60 <= grace_seconds <= 365 * 86400:
            raise HTTPException(422, "Grace period must be 60 seconds to one year")
        cutoff = time.time() - grace_seconds
        candidates = {}
        for digest, info in sorted(self.blobs.items()):
            if digest in self.protected:
                continue
            marker = self.folder / ".grace" / digest[7:]
            latest = info.st_mtime
            if marker.exists() or marker.is_symlink():
                latest = max(latest, _regular(marker).st_mtime)
            if latest <= cutoff:
                candidates[digest] = info.st_size
        return candidates


def _sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def renew_grace(folder, refs):
    if not refs:
        return
    directory = folder / ".grace"
    directory.mkdir(exist_ok=True)
    for digest in refs:
        marker = directory / digest[7:]
        if marker.is_symlink() or marker.exists():
            _regular(marker)
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            os.utime(fd, None)
            os.fsync(fd)
        finally:
            os.close(fd)
    _sync(directory)
    _sync(folder)


def recover(folder, tenant_id, factory, *, apply):
    """Uncommitted staged removals must be put back before the next write."""
    pending = folder / ".deleting"
    if not pending.exists():
        return
    for txn in pending.iterdir():
        _safe_dir(txn)
        if not _TX.fullmatch(txn.name):
            raise HTTPException(503, "Invalid OCI deletion journal")
        if not apply:
            raise HTTPException(409, "Pending deletion recovery. Apply GC before writing.")
        with factory() as db:
            receipt = db.get(PublicationIntent, txn.name)
            committed = receipt is not None
            if committed and (receipt.tenant_id, receipt.repository, receipt.operation_key, receipt.state) != (
                tenant_id,
                folder.name,
                "oci-retire:" + txn.name,
                "gc_committed",
            ):
                raise HTTPException(503, "Invalid OCI deletion receipt")
        for staged in txn.iterdir():
            kind, _, name = staged.name.partition(".")
            if kind not in _PATHS or not (_TAG if kind == "tag" else _HEX).fullmatch(name):
                raise HTTPException(503, "Unsafe OCI deletion journal")
            _regular(staged)
            target = folder / _PATHS[kind] / name
            if committed:
                staged.unlink()
            else:
                if target.exists() or target.is_symlink():
                    raise HTTPException(409, "OCI recovery target exists")
                os.rename(staged, target)
                _sync(target.parent)
        _sync(txn)
        txn.rmdir()
        _sync(pending)


def verify_writer(db, tenant_id, user_id, authorization=None):
    """Call under user and tenant locks, including after a long body transfer."""
    from .accounts import enabled
    from .db import User, Membership, RetiredTenant, ApiCredential

    user = db.get(User, user_id)
    if user is None or not enabled(db, user_id):
        raise HTTPException(401, "Inactive OCI publisher")
    if db.get(RetiredTenant, tenant_id) is not None:
        raise HTTPException(404, "Tenant is retired")
    if not user.is_admin:
        role = db.scalar(select(Membership.role).filter_by(tenant_id=tenant_id, user_id=user_id))
        if role not in ("publisher", "owner", "maintainer"):
            raise HTTPException(403, "Current tenant publisher permission required")
    if (authorization or "").startswith("Bearer ps_"):
        token_digest = hashlib.sha256(authorization[7:].encode()).hexdigest()
        credential = db.scalar(
            select(ApiCredential)
            .filter_by(digest=token_digest, tenant_id=tenant_id, creator_id=user_id, revoked=False, scope="publish")
            .with_for_update()
        )
        if credential is None:
            raise HTTPException(401, "Publication credential unavailable")
        expiry = credential.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            raise HTTPException(401, "Publication credential expired")


@contextmanager
def locked_writer(factory, tenant_id, actor, authorization):
    if factory is None:
        yield
        return
    with factory.begin() as db:
        lock_user(db, actor)
        lock_tenant(db, tenant_id)
        verify_writer(db, tenant_id, actor, authorization)
        yield


def retire(factory, tenant_id, actor, inventory, kind, names, authorization=None):
    """Stage selected names, update ownership and accounting, then finalize by DB receipt."""
    if not names:
        return
    from .storage_integration import record_change

    folder = inventory.folder
    if kind == "tag":
        if names[0] not in inventory.tags:
            raise HTTPException(404, "Unknown OCI tag")
    elif kind == "manifest":
        digest = "sha256:" + names[0]
        if digest not in inventory.manifests:
            raise HTTPException(404, "Unknown OCI manifest")
        if digest in inventory.dependencies:
            raise HTTPException(409, "Remove dependent tags or indexes first")
        renew_grace(folder, inventory.layers.get(digest))
    elif kind != "blob":
        raise ValueError("Unknown OCI object family")

    batch = uuid.uuid4().hex
    pending = folder / ".deleting"
    pending.mkdir(exist_ok=True)
    txn = pending / batch
    txn.mkdir(mode=0o700)
    _sync(pending)
    _sync(folder)
    try:
        with factory.begin() as db:
            items = {}
            if kind == "blob":
                for name in names:
                    digest = "sha256:" + name
                    if digest not in inventory.blobs or digest in inventory.protected:
                        raise HTTPException(409, "OCI blob is referenced or missing")
                    items[name] = db.get(OCIUploadOwner, oci_upload_key(tenant_id, folder.name, name))
            for user_id in sorted({actor} | {o.user_id for o in items.values() if o is not None}):
                lock_user(db, user_id)
            lock_tenant(db, tenant_id)
            verify_writer(db, tenant_id, actor, authorization)
            amount = 0
            for name in names:
                path = folder / _PATHS[kind] / name
                info = _regular(path)
                if kind == "blob":
                    if info != inventory.blobs["sha256:" + name]:
                        raise HTTPException(409, "OCI blob changed during collection")
                    rows = list(
                        db.scalars(
                            select(PublicationIntent)
                            .where(
                                PublicationIntent.tenant_id == tenant_id,
                                PublicationIntent.repository == folder.name,
                                PublicationIntent.digest == name,
                                PublicationIntent.state.in_(["prepared", "stored", "committed"]),
                            )
                            .order_by(PublicationIntent.id)
                            .with_for_update()
                        )
                    )
                    if any(row.state != "committed" for row in rows):
                        raise HTTPException(409, "Reconcile pending OCI publication before collection")
                    for row in rows:
                        row.state = "removed"
                    if items[name] is not None:
                        db.delete(items[name])
                    amount += info.st_size
                os.rename(path, txn / (kind + "." + name))
            _sync(txn)
            _sync(folder / _PATHS[kind])
            if amount:
                record_change(db, tenant_id, "oci-gc:" + batch, -amount)
            db.add(
                PublicationIntent(
                    id=batch,
                    tenant_id=tenant_id,
                    repository=folder.name,
                    operation_key="oci-retire:" + batch,
                    size=amount,
                    state="gc_committed",
                    digest=hashlib.sha256(json.dumps(names).encode()).hexdigest(),
                    updated_at=datetime.now(timezone.utc),
                )
            )
            audit.append_in_business_transaction(
                db,
                actor_id=actor,
                tenant_id=tenant_id,
                action="oci." + kind + ".delete",
                resource="/api/oci/{slug}/{project}/lifecycle",
                method="POST" if kind == "blob" else "DELETE",
                status_code=200 if kind == "blob" else 202,
            )
    finally:
        recover(folder, tenant_id, factory, apply=True)


class PinnedBlob:
    """Hold a reader across a concurrent rename or unlink until ASGI finishes."""

    def __init__(self, path):
        try:
            self.stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")
        except OSError as exc:
            raise HTTPException(404, "Blob unavailable") from exc
        info = os.fstat(self.stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            self.stream.close()
            raise HTTPException(503, "Unsafe OCI blob")
        self.size = info.st_size

    def verify(self, expected):
        checksum = hashlib.sha256()
        for chunk in iter(lambda: self.stream.read(1024**2), b""):
            checksum.update(chunk)
        if checksum.hexdigest() != expected:
            self.stream.close()
            raise HTTPException(503, "Blob checksum mismatch")

    def open(self, mode):
        if mode != "rb":
            raise ValueError("OCI snapshots are read-only")
        return self.stream
