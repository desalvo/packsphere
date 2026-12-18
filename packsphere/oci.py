"""Small OCI Distribution subset: tenant-scoped blobs and image manifests.

This module intentionally does not claim full OCI conformance: it currently handles
monolithic and resumable local-filesystem uploads; it is not fully OCI compliant.
"""

import hashlib
import json
import os
import re
import tempfile
import uuid
import fcntl
import time
from contextlib import contextmanager, nullcontext
from functools import wraps
from .oci_storage_inventory import blob_bytes as oci_blob_bytes
from .writer_fencing import coordinated_writer_lock, WriterFenceBusy
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from urllib.parse import quote

NAME = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")
DIGEST = re.compile(r"^sha256:[a-f0-9]{64}$")
REF = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
SESSION_MAX_AGE_SECONDS = 24 * 60 * 60
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_TAG_PAGE_SIZE = 1000
MAX_MANIFEST_DESCRIPTORS = 1024


def sha256_file(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def durable_directory_sync(directory: Path) -> None:
    """Flush a POSIX directory after an atomic rename (persist the directory entry)."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    descriptor = os.open(directory, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def rollback_partial_upload(part: Path, committed_size: int) -> None:
    """Leave a resumable upload at its last acknowledged offset after a failed stream."""
    with part.open("r+b") as stream:
        stream.truncate(committed_size)
        stream.flush()
        os.fsync(stream.fileno())


MANIFEST_TYPES = {
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}


def router(
    root: Path,
    tenant_lookup,
    authorize,
    max_bytes: int,
    quota_admission=None,
    publication_journal=None,
    *,
    fencing_engine=None,
    fencing_resource=None,
    max_bytes_provider=None,
    blob_meter=None,
    download_meter=None,
):
    if (fencing_engine is None) != (fencing_resource is None):
        raise ValueError("Writer fencing engine and resource must be configured together")
    r = APIRouter()

    def upload_limit():
        return int(max_bytes_provider()) if max_bytes_provider is not None else max_bytes

    def fenced_maintenance(endpoint):
        @wraps(endpoint)
        def guarded(*args, **kwargs):
            if kwargs.get("dry_run", True):
                return endpoint(*args, **kwargs)
            fence = (
                coordinated_writer_lock(fencing_engine, fencing_resource)
                if fencing_engine is not None
                else nullcontext(lambda: None)
            )
            try:
                with fence as assert_fence:
                    assert_fence()
                    result = endpoint(*args, **kwargs)
                    assert_fence()
                    return result
            except WriterFenceBusy as exc:
                raise HTTPException(503, "Recovery capture blocks OCI mutation") from exc

        return guarded

    def fenced_mutation(endpoint):
        """Guard complete OCI mutations, including uploads and durable publication.

        The wrapper keeps the original FastAPI signature for dependency injection.
        GET/HEAD on mixed-method endpoints do not need a writer lock.
        """

        @wraps(endpoint)
        async def guarded(*args, **kwargs):
            request = kwargs.get("request")
            if request is not None and request.method in ("GET", "HEAD"):
                return await endpoint(*args, **kwargs)
            fence = (
                coordinated_writer_lock(fencing_engine, fencing_resource)
                if fencing_engine is not None
                else nullcontext(lambda: None)
            )
            try:
                with fence as assert_fence:
                    assert_fence()
                    result = await endpoint(*args, **kwargs)
                    assert_fence()
                    return result
            except WriterFenceBusy as exc:
                raise HTTPException(503, "Recovery capture blocks OCI mutation") from exc

        return guarded

    def coordinates(slug: str, project: str):
        if not NAME.fullmatch(slug) or not NAME.fullmatch(project):
            raise HTTPException(404, "Repository not found")
        tenant = tenant_lookup(slug)
        if tenant is None:
            raise HTTPException(404, "Repository not found")
        folder = root / "oci" / str(tenant.id) / project
        # Reject directory redirection outside of the configured storage root.
        if any(parent.is_symlink() for parent in (root / "oci", root / "oci" / str(tenant.id), folder)):
            raise HTTPException(503, "Unsafe repository directory")
        return tenant, folder

    def require_read(slug: str, folder: Path, authorization: str | None):
        # Default to public for backward compatibility; private repositories are explicit.
        policy = folder / "visibility.json"
        if policy.is_symlink():
            raise HTTPException(503, "Unsafe repository policy")
        if policy.is_file():
            try:
                private = json.loads(policy.read_text()).get("visibility") == "private"
            except (ValueError, OSError):
                raise HTTPException(503, "Repository policy unavailable") from None
            if private:
                authorize(slug, authorization, publish=False, project=folder.name)

    @r.put("/api/oci/{slug}/{project}/visibility")
    @fenced_mutation
    async def configure_visibility(
        slug: str, project: str, request: Request, authorization: str | None = Header(default=None)
    ):
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        try:
            data = await request.json()
        except ValueError:
            raise HTTPException(400, "Invalid JSON") from None
        if not isinstance(data, dict) or data.get("visibility") not in ("public", "private"):
            raise HTTPException(422, "Visibility must be public or private")
        folder.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".visibility-")
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump({"visibility": data["visibility"]}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, folder / "visibility.json")
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return {"visibility": data["visibility"]}

    @contextmanager
    def tenant_quota_lock(tenant):
        """Serialize blob commits across every repository of one tenant on POSIX storage."""
        home = root / "oci" / str(tenant.id)
        home.mkdir(parents=True, exist_ok=True)
        quota_path = home / ".quota.lock"
        if quota_path.is_symlink():
            raise HTTPException(503, "Unsafe quota lock")
        with quota_path.open("a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def tenant_blob_usage(tenant):
        home = root / "oci" / str(tenant.id)
        return oci_blob_bytes(home)

    def enforce_blob_quota(tenant, target, size):
        if target.is_symlink():
            raise HTTPException(503, "Unsafe blob target")
        if target.exists() and (not target.is_file() or sha256_file(target) != target.name):
            raise HTTPException(503, "Existing blob checksum mismatch")
        if tenant.quota_bytes is not None and not target.exists():
            if tenant_blob_usage(tenant) + size > tenant.quota_bytes:
                raise HTTPException(413, "OCI tenant storage quota exceeded")

    @contextmanager
    def admit(tenant, folder, target, size):
        if quota_admission is None or target.exists():
            yield
        else:
            with quota_admission(tenant, folder, target, size):
                yield

    @contextmanager
    def track_blob(tenant, project: str, digest: str, size: int, operation_key: str):
        """Write a durable publication intent before POSIX publication.

        Successful publication transitions to committed; failed/incomplete writes
        remain prepared so the read-only recovery inspection can find them.
        """
        if publication_journal is None:
            yield
        else:
            with publication_journal(tenant, project, digest[7:], size, operation_key):
                yield

    def blob_path(folder: Path, digest: str):
        if not DIGEST.fullmatch(digest):
            raise HTTPException(400, "Invalid digest")
        return folder / "blobs" / "sha256" / digest[7:]

    @r.get("/api/oci/{slug}/{project}/integrity")
    def inspect_repository_integrity(
        slug: str,
        project: str,
        limit: int = 100,
        after: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        """Read-only, bounded scan for repository publishers; never follows blob symlinks.

        Intended for reconciliation diagnostics, not as a substitute for an
        atomic database/storage accounting transaction.
        """
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        if not 1 <= limit <= 1000:
            raise HTTPException(422, "Limit must be between 1 and 1000")
        if after is not None and not re.fullmatch(r"[a-f0-9]{64}", after):
            raise HTTPException(422, "Invalid continuation cursor")
        store = folder / "blobs" / "sha256"
        if store.is_symlink():
            raise HTTPException(503, "Unsafe blob directory")
        if not store.exists():
            return {"blobs": [], "next": None, "count": 0, "bytes": 0, "corrupt": 0}
        if not store.is_dir():
            raise HTTPException(503, "Invalid blob directory")
        names = sorted(p.name for p in store.iterdir() if re.fullmatch(r"[a-f0-9]{64}", p.name))
        if after is not None:
            names = [name for name in names if name > after]
        selected = names[:limit]
        rows = []
        total = 0
        corrupt = 0
        for name in selected:
            path = store / name
            if path.is_symlink() or not path.is_file():
                rows.append({"digest": "sha256:" + name, "status": "unsafe", "size": None})
                corrupt += 1
                continue
            try:
                size = path.stat().st_size
                good = sha256_file(path) == name
            except OSError:
                rows.append({"digest": "sha256:" + name, "status": "unreadable", "size": None})
                corrupt += 1
                continue
            rows.append({"digest": "sha256:" + name, "status": "ok" if good else "mismatch", "size": size})
            total += size
            corrupt += not good
        return {
            "blobs": rows,
            "next": selected[-1] if len(names) > limit else None,
            "count": len(rows),
            "bytes": total,
            "corrupt": corrupt,
        }

    @r.get("/api/oci/{slug}/{project}/integrity/tags")
    def inspect_tag_integrity(
        slug: str,
        project: str,
        limit: int = 100,
        after: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        """Read-only scan of tag pointers and their referenced immutable manifests."""
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        if isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise HTTPException(422, "Limit must be between 1 and 1000")
        if after is not None and not REF.fullmatch(after):
            raise HTTPException(422, "Invalid continuation cursor")
        tags = folder / "tags"
        manifests = folder / "manifests" / "sha256"
        if tags.is_symlink() or manifests.is_symlink() or (folder / "manifests").is_symlink():
            raise HTTPException(503, "Unsafe manifest or tag directory")
        if not tags.exists():
            return {"tags": [], "next": None, "count": 0, "broken": 0}
        if not tags.is_dir():
            raise HTTPException(503, "Invalid tag directory")
        names = sorted(p.name for p in tags.iterdir() if REF.fullmatch(p.name))
        if after is not None:
            names = [name for name in names if name > after]
        page = names[:limit]
        rows = []
        for name in page:
            pointer = tags / name
            digest = None
            status = "ok"
            if pointer.is_symlink() or not pointer.is_file():
                status = "unsafe"
            else:
                try:
                    if pointer.stat().st_size > 256:
                        status = "invalid"
                    else:
                        digest = pointer.read_text(encoding="ascii").strip()
                        if not DIGEST.fullmatch(digest):
                            status = "invalid"
                        else:
                            manifest = manifests / digest[7:]
                            if manifest.is_symlink() or not manifest.is_file():
                                status = "missing"
                            elif manifest.stat().st_size > MAX_MANIFEST_BYTES:
                                status = "oversized"
                            elif sha256_file(manifest) != digest[7:]:
                                status = "mismatch"
                except (OSError, UnicodeError):
                    status = "unreadable"
            rows.append(
                {"tag": name, "digest": digest if digest and DIGEST.fullmatch(digest) else None, "status": status}
            )
        return {
            "tags": rows,
            "next": page[-1] if len(names) > limit else None,
            "count": len(rows),
            "broken": sum(row["status"] != "ok" for row in rows),
        }

    @r.get("/api/oci/{slug}/{project}/integrity/summary")
    def inspect_integrity_summary(slug: str, project: str, authorization: str | None = Header(default=None)):
        """Bounded metadata-only repository overview for authenticated publishers.

        This is deliberately NOT a proof of checksum integrity: use the paginated
        integrity endpoints for content verification. Counts are inventory counts.
        """
        tenant, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        paths = {
            "blobs": folder / "blobs" / "sha256",
            "manifests": folder / "manifests" / "sha256",
            "tags": folder / "tags",
            "uploads": folder / "uploads",
        }
        for kind, path in paths.items():
            for ancestor in (path.parent, path):
                if ancestor.is_symlink():
                    raise HTTPException(503, "Unsafe " + kind + " directory")
            if path.exists() and not path.is_dir():
                raise HTTPException(503, "Invalid " + kind + " directory")
        counts = {name: 0 for name in paths}
        sizes = {"blobs": 0, "manifests": 0, "uploads": 0}
        unsafe = 0
        for kind, path in paths.items():
            if not path.exists():
                continue
            for entry in path.iterdir():
                valid = (
                    re.fullmatch(r"[a-f0-9]{64}", entry.name)
                    if kind in ("blobs", "manifests")
                    else REF.fullmatch(entry.name)
                    if kind == "tags"
                    else entry.name.endswith(".part") and _is_uuid(entry.name[:-5])
                )
                if not valid:
                    continue
                if entry.is_symlink() or not entry.is_file():
                    unsafe += 1
                    continue
                try:
                    stat = entry.stat()
                except OSError:
                    unsafe += 1
                    continue
                counts[kind] += 1
                if kind in sizes:
                    sizes[kind] += stat.st_size
        return {
            "tenant": slug,
            "repository": project,
            "tenant_id": tenant.id,
            "counts": counts,
            "bytes": sizes,
            "unsafe_entries": unsafe,
            "checksum_verified": False,
        }

    def _is_uuid(value: str) -> bool:
        try:
            return str(uuid.UUID(value)) == value
        except (ValueError, TypeError):
            return False

    @r.get("/v2/")
    def ping():
        return Response(status_code=200, headers={"Docker-Distribution-API-Version": "registry/2.0"})

    @contextmanager
    def upload_lock(folder: Path, upload_id: str):
        locks = folder / "uploads"
        locks.mkdir(parents=True, exist_ok=True)
        lock_path = locks / (upload_id + ".lock")
        if lock_path.is_symlink():
            raise HTTPException(503, "Unsafe upload lock")
        with lock_path.open("a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield locks / (upload_id + ".part")
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def upload_session(folder: Path, upload_id: str):
        try:
            uuid.UUID(upload_id)
        except (ValueError, TypeError):
            raise HTTPException(404, "Unknown upload session") from None
        part = folder / "uploads" / (upload_id + ".part")
        if (folder / "uploads").is_symlink() or part.is_symlink() or not part.is_file():
            raise HTTPException(404, "Unknown upload session")
        if time.time() - part.stat().st_mtime > SESSION_MAX_AGE_SECONDS:
            raise HTTPException(410, "Upload session expired")
        return part

    def _expired_uploads(folder: Path, now: float):
        """Enumerate eligible temporary OCI sessions without following symlinks."""
        uploads = folder / "uploads"
        if uploads.is_symlink():
            raise HTTPException(503, "Unsafe uploads directory")
        if not uploads.exists():
            return []
        if not uploads.is_dir():
            raise HTTPException(503, "Invalid uploads directory")
        sessions = []
        for part in uploads.iterdir():
            if part.is_symlink() or not part.name.endswith(".part"):
                continue
            try:
                uuid.UUID(part.name[:-5])
                stat = part.stat()
            except (ValueError, OSError):
                continue
            if not part.is_file() or now - stat.st_mtime <= SESSION_MAX_AGE_SECONDS:
                continue
            sessions.append((part.name[:-5], stat.st_size))
        return sorted(sessions)

    @r.get("/api/oci/{slug}/{project}/uploads/maintenance")
    def inspect_expired_uploads(
        slug: str,
        project: str,
        limit: int = 100,
        after: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        if not 1 <= limit <= 1000:
            raise HTTPException(422, "Limit must be between 1 and 1000")
        if after is not None:
            try:
                after = str(uuid.UUID(after))
            except (ValueError, TypeError):
                raise HTTPException(422, "Invalid upload cursor") from None
        now = time.time()
        sessions = _expired_uploads(folder, now)
        # Report active temporary uploads as well without dereferencing symlinks.
        active_count = active_bytes = 0
        uploads = folder / "uploads"
        if uploads.exists() and uploads.is_dir() and not uploads.is_symlink():
            for candidate in uploads.iterdir():
                if candidate.is_symlink() or not candidate.name.endswith(".part") or not candidate.is_file():
                    continue
                try:
                    uuid.UUID(candidate.name[:-5])
                    stat = candidate.stat()
                except (OSError, ValueError):
                    continue
                if now - stat.st_mtime <= SESSION_MAX_AGE_SECONDS:
                    active_count += 1
                    active_bytes += stat.st_size
        visible = [(uid, size) for uid, size in sessions if after is None or uid > after]
        page = visible[:limit]
        return {
            "expired_sessions": len(sessions),
            "reclaimable_bytes": sum(s for _, s in sessions),
            "max_age_seconds": SESSION_MAX_AGE_SECONDS,
            "active_sessions": active_count,
            "active_bytes": active_bytes,
            "sessions": [{"upload_id": uid, "bytes": size} for uid, size in page],
            "next_cursor": page[-1][0] if len(visible) > limit else None,
        }

    @r.post("/api/oci/{slug}/{project}/uploads/maintenance")
    @fenced_maintenance
    def purge_expired_uploads(
        slug: str,
        project: str,
        dry_run: bool = True,
        limit: int = 100,
        authorization: str | None = Header(default=None),
    ):
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        if not 1 <= limit <= 1000:
            raise HTTPException(422, "Limit must be between 1 and 1000")
        selected = _expired_uploads(folder, time.time())[:limit]
        deleted = 0
        reclaimed = 0
        if not dry_run:
            for uid, _ in selected:
                lock_path = folder / "uploads" / (uid + ".lock")
                part = folder / "uploads" / (uid + ".part")
                if lock_path.is_symlink() or part.is_symlink():
                    continue
                try:
                    with lock_path.open("a+b") as handle:
                        try:
                            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            continue
                        try:
                            if not part.is_file() or part.is_symlink():
                                continue
                            stat = part.stat()
                            if time.time() - stat.st_mtime <= SESSION_MAX_AGE_SECONDS:
                                continue
                            part.unlink()
                            deleted += 1
                            reclaimed += stat.st_size
                        finally:
                            fcntl.flock(handle, fcntl.LOCK_UN)
                except OSError:
                    continue
        return {
            "dry_run": dry_run,
            "eligible_sessions": len(selected),
            "eligible_bytes": sum(s for _, s in selected),
            "deleted_sessions": deleted,
            "reclaimed_bytes": reclaimed,
        }

    @r.post("/v2/{slug}/{project}/blobs/uploads")
    @r.post("/v2/{slug}/{project}/blobs/uploads/")
    @fenced_mutation
    async def start_upload(
        slug: str,
        project: str,
        request: Request,
        digest: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        if digest is not None:
            return await blob_upload(slug, project, request, digest, authorization)
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        upload_id = str(uuid.uuid4())
        (folder / "uploads").mkdir(parents=True, exist_ok=True)
        with upload_lock(folder, upload_id) as part:
            part.touch(exist_ok=False)
        url = f"/v2/{slug}/{project}/blobs/uploads/{upload_id}"
        return Response(
            status_code=202,
            headers={"Location": url, "Docker-Upload-UUID": upload_id, "Range": "0-0", "Content-Length": "0"},
        )

    @r.api_route("/v2/{slug}/{project}/blobs/uploads/{upload_id}", methods=["GET", "HEAD", "PATCH", "PUT", "DELETE"])
    @fenced_mutation
    async def upload_session_route(
        slug: str,
        project: str,
        upload_id: str,
        request: Request,
        digest: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        tenant, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        upload_session(folder, upload_id)
        url = f"/v2/{slug}/{project}/blobs/uploads/{upload_id}"
        with upload_lock(folder, upload_id) as part:
            upload_session(folder, upload_id)
            if request.method == "DELETE":
                part.unlink()
                return Response(status_code=204, headers={"Docker-Upload-UUID": upload_id})
            if request.method in ("GET", "HEAD"):
                size = part.stat().st_size
                return Response(
                    status_code=204,
                    headers={"Location": url, "Docker-Upload-UUID": upload_id, "Range": f"0-{max(size - 1, 0)}"},
                )
            if request.method == "PUT" and (digest is None or not DIGEST.fullmatch(digest)):
                raise HTTPException(400, "SHA-256 digest required to complete upload")
            start = part.stat().st_size
            if start > upload_limit():
                raise HTTPException(413, "Upload exceeds limit")
            content_range = request.headers.get("content-range")
            if content_range:
                match = re.fullmatch(r"(?:bytes )?(\d+)-(\d+)", content_range)
                if not match or int(match.group(1)) != start or int(match.group(2)) < start:
                    raise HTTPException(416, "Unexpected upload offset")
            if request.method == "PATCH" and request.headers.get("content-type", "").split(";")[0] not in (
                "",
                "application/octet-stream",
            ):
                raise HTTPException(415, "Unsupported upload content type")
            declared_length = request.headers.get("content-length")
            if declared_length is not None and (
                not declared_length.isdecimal() or int(declared_length) > upload_limit() - start
            ):
                raise HTTPException(413, "Invalid or oversized Content-Length")
            consumed = 0
            try:
                with part.open("ab") as stream:
                    async for block in request.stream():
                        consumed += len(block)
                        if start + consumed > upload_limit():
                            raise HTTPException(413, "Upload exceeds limit")
                        stream.write(block)
                    stream.flush()
                    os.fsync(stream.fileno())
            except BaseException:
                # The previously acknowledged offset must survive a client disconnect,
                # request-stream failure, cancellation, or size-limit rejection.
                rollback_partial_upload(part, start)
                raise
            size = part.stat().st_size
            if declared_length is not None and consumed != int(declared_length):
                rollback_partial_upload(part, start)
                raise HTTPException(400, "Content-Length mismatch")
            if content_range and int(match.group(2)) != size - 1:
                rollback_partial_upload(part, start)
                raise HTTPException(416, "Content-Range length mismatch")
            if request.method == "PATCH":
                return Response(
                    status_code=202,
                    headers={"Location": url, "Docker-Upload-UUID": upload_id, "Range": f"0-{max(size - 1, 0)}"},
                )
            if "sha256:" + sha256_file(part) != digest:
                raise HTTPException(400, "Blob digest mismatch")
            target = blob_path(folder, digest)
            target.parent.mkdir(parents=True, exist_ok=True)
            with tenant_quota_lock(tenant):
                enforce_blob_quota(tenant, target, size)
                with (
                    track_blob(tenant, project, digest, size, "oci-resumable:" + upload_id),
                    admit(tenant, folder, target, size),
                ):
                    if target.is_symlink():
                        raise HTTPException(503, "Unsafe blob target")
                    if target.exists():
                        part.unlink()
                    else:
                        os.replace(part, target)
                        durable_directory_sync(target.parent)
            if blob_meter is not None:
                blob_meter(tenant, project, digest, size)
            return Response(
                status_code=201,
                headers={
                    "Location": f"/v2/{slug}/{project}/blobs/{digest}",
                    "Docker-Content-Digest": digest,
                    "Content-Length": "0",
                },
            )

    async def blob_upload(
        slug: str,
        project: str,
        request: Request,
        digest: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        """OCI cross-request-free monolithic upload (POST ?digest=sha256:...)."""
        tenant, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        if digest is None or not DIGEST.fullmatch(digest):
            raise HTTPException(400, "Only monolithic uploads with sha256 digest are supported")
        target = blob_path(folder, digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(prefix=".upload-", dir=target.parent)
        total = 0
        checksum = hashlib.sha256()
        try:
            with os.fdopen(fd, "wb") as f:
                # The maintenance sweeper may only reclaim unlocked staging files.
                fcntl.flock(f, fcntl.LOCK_EX)
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > upload_limit():
                        raise HTTPException(413, "Blob exceeds upload limit")
                    checksum.update(chunk)
                    f.write(chunk)
                f.flush()
                os.fsync(f.fileno())
            if "sha256:" + checksum.hexdigest() != digest:
                raise HTTPException(400, "Blob digest mismatch")
            with tenant_quota_lock(tenant):
                enforce_blob_quota(tenant, target, total)
                with (
                    track_blob(tenant, project, digest, total, "oci-monolithic:" + uuid.uuid4().hex),
                    admit(tenant, folder, target, total),
                ):
                    if target.is_symlink():
                        raise HTTPException(503, "Unsafe blob target")
                    if not target.exists():
                        os.replace(temp, target)
                        durable_directory_sync(target.parent)
            if blob_meter is not None:
                blob_meter(tenant, project, digest, total)
            return Response(
                status_code=201,
                headers={"Docker-Content-Digest": digest, "Location": f"/v2/{slug}/{project}/blobs/{digest}"},
            )
        finally:
            if os.path.exists(temp):
                os.unlink(temp)

    @r.api_route("/v2/{slug}/{project}/blobs/{digest}", methods=["GET", "HEAD"])
    def get_blob(
        slug: str, project: str, digest: str, request: Request, authorization: str | None = Header(default=None)
    ):
        tenant, folder = coordinates(slug, project)
        require_read(slug, folder, authorization)
        p = blob_path(folder, digest)
        if p.is_symlink() or not p.is_file():
            raise HTTPException(404, "Blob not found")
        if sha256_file(p) != digest[7:]:
            raise HTTPException(503, "Blob checksum mismatch")
        size = p.stat().st_size
        headers = {
            "Docker-Content-Digest": digest,
            "Cache-Control": "public, max-age=31536000, immutable",
            "Accept-Ranges": "bytes",
        }
        start, end, status = 0, size - 1, 200
        range_header = request.headers.get("range")
        if range_header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
            if not match or not any(match.groups()):
                return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
            left, right = match.groups()
            if left:
                start = int(left)
                end = min(int(right), size - 1) if right else size - 1
            else:
                count = int(right)
                start = max(0, size - count)
            if size == 0 or start >= size or end < start or (not left and int(right) == 0):
                return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
            status = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        length = max(0, end - start + 1)
        headers["Content-Length"] = str(length)
        if request.method == "HEAD":
            return Response(status_code=status, headers=headers)

        def counted_chunks():
            transferred = 0
            try:
                with p.open("rb") as stream:
                    stream.seek(start)
                    remaining = length
                    while remaining:
                        chunk = stream.read(min(1024 * 1024, remaining))
                        if not chunk:
                            break
                        transferred += len(chunk)
                        remaining -= len(chunk)
                        yield chunk
            finally:
                if transferred and download_meter is not None:
                    download_meter(tenant, project, digest, transferred)

        return StreamingResponse(
            counted_chunks(), status_code=status, media_type="application/octet-stream", headers=headers
        )

    def manifest_file(folder: Path, reference: str):
        if not (DIGEST.fullmatch(reference) or REF.fullmatch(reference)):
            raise HTTPException(400, "Invalid reference")
        if reference.startswith("sha256:"):
            return folder / "manifests" / "sha256" / reference[7:]
        return folder / "tags" / reference

    @r.put("/v2/{slug}/{project}/manifests/{reference}")
    @fenced_mutation
    async def put_manifest(
        slug: str, project: str, reference: str, request: Request, authorization: str | None = Header(default=None)
    ):
        _, folder = coordinates(slug, project)
        authorize(slug, authorization, publish=True, project=project)
        media_type = request.headers.get("content-type", "").split(";")[0].strip()
        if media_type not in MANIFEST_TYPES:
            raise HTTPException(415, "Unsupported OCI/Docker manifest media type")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > min(upload_limit(), MAX_MANIFEST_BYTES):
                raise HTTPException(413, "Manifest too large")
            body.extend(chunk)
        body = bytes(body)
        try:
            payload = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise HTTPException(400, "Invalid manifest JSON") from None
        if (
            not isinstance(payload, dict)
            or type(payload.get("schemaVersion")) is not int
            or payload["schemaVersion"] != 2
        ):
            raise HTTPException(400, "Unsupported manifest schema")
        declared_media = payload.get("mediaType")
        if declared_media is not None and declared_media != media_type:
            raise HTTPException(400, "Manifest mediaType conflicts with Content-Type")
        # Enforce OCI descriptor integrity before making a manifest visible.
        # Index descriptors must reference an already published immutable manifest.
        index_type = media_type in (
            "application/vnd.oci.image.index.v1+json",
            "application/vnd.docker.distribution.manifest.list.v2+json",
        )
        descriptors = (
            payload.get("manifests")
            if index_type
            else [payload.get("config"), *payload.get("layers", [])]
            if isinstance(payload.get("layers"), list)
            else None
        )
        if not isinstance(descriptors, list) or not descriptors or len(descriptors) > MAX_MANIFEST_DESCRIPTORS:
            raise HTTPException(400, "Invalid manifest descriptors")
        for descriptor in descriptors:
            if not isinstance(descriptor, dict) or not isinstance(descriptor.get("mediaType"), str):
                raise HTTPException(400, "Malformed descriptor")
            digest_value = descriptor.get("digest")
            size_value = descriptor.get("size")
            if (
                not isinstance(digest_value, str)
                or not DIGEST.fullmatch(digest_value)
                or type(size_value) is not int
                or size_value < 0
            ):
                raise HTTPException(400, "Invalid descriptor digest or size")
            target = manifest_file(folder, digest_value) if index_type else blob_path(folder, digest_value)
            if target.is_symlink() or not target.is_file():
                raise HTTPException(400, "Referenced content is missing")
            if target.stat().st_size != size_value:
                raise HTTPException(400, "Referenced content has wrong size")
            if sha256_file(target) != digest_value[7:]:
                raise HTTPException(400, "Referenced content checksum mismatch")
        sha = hashlib.sha256(body).hexdigest()
        digest = "sha256:" + sha
        if reference.startswith("sha256:") and reference != digest:
            raise HTTPException(400, "Manifest digest mismatch")
        p = manifest_file(folder, digest)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_symlink():
            raise HTTPException(503, "Unsafe manifest target")
        if p.exists() and (not p.is_file() or sha256_file(p) != sha):
            raise HTTPException(503, "Existing manifest checksum mismatch")
        if not p.exists():
            fd, temp = tempfile.mkstemp(dir=p.parent, prefix=".manifest-")
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(body)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temp, p)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
        # A tag is a small pointer to an immutable digest; replace it atomically.
        if not reference.startswith("sha256:"):
            tag = manifest_file(folder, reference)
            tag.parent.mkdir(parents=True, exist_ok=True)
            if tag.is_symlink():
                raise HTTPException(503, "Unsafe tag target")
            fd, temp = tempfile.mkstemp(dir=tag.parent, prefix=".tag-")
            try:
                with os.fdopen(fd, "w") as f:
                    f.write(digest + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temp, tag)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
        return Response(
            status_code=201,
            headers={"Docker-Content-Digest": digest, "Location": f"/v2/{slug}/{project}/manifests/{digest}"},
        )

    @r.api_route("/v2/{slug}/{project}/manifests/{reference}", methods=["GET", "HEAD"])
    def get_manifest(
        slug: str, project: str, reference: str, request: Request, authorization: str | None = Header(default=None)
    ):
        _, folder = coordinates(slug, project)
        require_read(slug, folder, authorization)
        p = manifest_file(folder, reference)
        if p.is_symlink():
            raise HTTPException(503, "Unsafe manifest pointer")
        if not p.is_file():
            raise HTTPException(404, "Manifest not found")
        if not reference.startswith("sha256:"):
            digest = p.read_text().strip()
            if not DIGEST.fullmatch(digest):
                raise HTTPException(503, "Invalid manifest pointer")
            p = manifest_file(folder, digest)
        else:
            digest = reference
        if p.is_symlink() or not p.is_file():
            raise HTTPException(404, "Manifest unavailable")
        if p.stat().st_size > MAX_MANIFEST_BYTES:
            raise HTTPException(503, "Manifest exceeds safety limit")
        body = p.read_bytes()
        if hashlib.sha256(body).hexdigest() != digest[7:]:
            raise HTTPException(503, "Manifest checksum mismatch")
        try:
            obj = json.loads(body)
            media = obj.get("mediaType", "application/vnd.oci.image.manifest.v1+json")
        except (ValueError, AttributeError):
            raise HTTPException(503, "Corrupt manifest") from None
        if media not in MANIFEST_TYPES:
            raise HTTPException(503, "Unsupported stored manifest media type")
        # A stored manifest must remain syntactically a version-2 manifest.
        if not isinstance(obj, dict) or type(obj.get("schemaVersion")) is not int or obj["schemaVersion"] != 2:
            raise HTTPException(503, "Corrupt manifest schema")
        headers = {
            "Docker-Content-Digest": digest,
            "Content-Length": str(len(body)),
            "Cache-Control": "public, max-age=31536000, immutable" if reference.startswith("sha256:") else "no-cache",
        }
        if request.method == "HEAD":
            return Response(status_code=200, media_type=media, headers=headers)
        return Response(content=body, media_type=media, headers=headers)

    @r.get("/v2/{slug}/{project}/tags/list")
    def list_tags(
        slug: str,
        project: str,
        response: Response,
        n: int | None = None,
        last: str | None = None,
        authorization: str | None = Header(default=None),
    ):
        _, folder = coordinates(slug, project)
        require_read(slug, folder, authorization)
        if n is not None and (n < 1 or n > MAX_TAG_PAGE_SIZE):
            raise HTTPException(400, "Invalid tag page size")
        if last is not None and not REF.fullmatch(last):
            raise HTTPException(400, "Invalid tag cursor")
        tags = folder / "tags"
        if tags.is_symlink():
            raise HTTPException(503, "Unsafe tag directory")
        names = (
            sorted(f.name for f in tags.iterdir() if f.is_file() and not f.is_symlink() and REF.fullmatch(f.name))
            if tags.is_dir() and not tags.is_symlink()
            else []
        )
        if last is not None:
            names = [name for name in names if name > last]
        if n is not None:
            page = names[:n]
            if len(names) > n:
                response.headers["Link"] = (
                    f'</v2/{slug}/{project}/tags/list?n={n}&last={quote(page[-1], safe="")}>; rel="next"'
                )
            names = page
        return {"name": f"{slug}/{project}", "tags": names}

    return r
