"""Consistent database backups, retention, authenticated replica transfer.

DB backups are *not* complete artifact/volume backups. PostgreSQL external
secrets, WAL/PITR, Kubernetes state, repository assets require separate plans.
"""

from __future__ import annotations
import hashlib
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.engine import make_url
from .db import BackupRecord
from .http_request import NoRedirect, http_request

NAME = re.compile(r"packsphere-db-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}\.(?:dump|sqlite3)\Z")


def backup_root(settings):
    return Path(settings.backup_path or Path(settings.storage_root) / "backup").resolve()


def _s3_key(settings, filename):
    prefix = settings.backup_prefix.strip("/")
    if not prefix or any(part in ("", ".", "..") for part in prefix.split("/")):
        raise ValueError("Invalid backup S3 prefix")
    return prefix + "/" + filename


def _client(settings):
    from .storage import make_store, S3Store

    store = make_store(settings)
    if not isinstance(store, S3Store):
        raise ValueError("Expected S3 storage")
    return store


def write_file(settings, source, name):
    if not NAME.fullmatch(name):
        raise ValueError("Unsafe backup name")
    if settings.storage_backend == "s3":
        store = _client(settings)
        kwargs = {} if store.encryption == "none" else {"ServerSideEncryption": store.encryption}
        with source.open("rb") as fp:
            store.client.upload_fileobj(fp, store.bucket, _s3_key(settings, name), ExtraArgs=kwargs)
        return
    root = backup_root(settings)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = root / name
    if target.exists() or target.is_symlink():
        raise FileExistsError(name)
    # Stage on the same filesystem. Readers never see a partial backup under
    # its final name, even if copyfileobj crashes or another writer races us.
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=root, prefix=".packsphere-stage-", delete=False) as out:
            staged = Path(out.name)
            os.fchmod(out.fileno(), 0o600)
            with source.open("rb") as inp:
                shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        # Hard-link publication is atomic and fails if a competing writer has
        # already published this name. os.replace() would overwrite it.
        os.link(staged, target, follow_symlinks=False)
        # The directory sync is part of publication. If it fails, the backup
        # cannot be acknowledged as durable. Revoke only our own inode: another
        # writer may have replaced the directory entry in the meantime.
        published_stat = staged.stat()
        directory_fd = None
        try:
            directory_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            os.fsync(directory_fd)
        except OSError:
            try:
                current = target.lstat()
                if (current.st_dev, current.st_ino) == (published_stat.st_dev, published_stat.st_ino):
                    target.unlink()
                    # Best effort to persist the rollback of the failed publish.
                    if directory_fd is not None:
                        try:
                            os.fsync(directory_fd)
                        except OSError:
                            pass
            except FileNotFoundError:
                pass
            raise
        finally:
            if directory_fd is not None:
                os.close(directory_fd)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


@contextmanager
def read_file(settings, name):
    if not NAME.fullmatch(name):
        raise ValueError("Unsafe backup name")
    if settings.storage_backend == "s3":
        store = _client(settings)
        with tempfile.TemporaryDirectory(prefix="packsphere-backup-") as tmp:
            path = Path(tmp) / name
            with path.open("wb") as out:
                store.client.download_fileobj(store.bucket, _s3_key(settings, name), out)
            yield path
    else:
        path = backup_root(settings) / name
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError(name)
        yield path


def delete_file(settings, name):
    if not NAME.fullmatch(name):
        raise ValueError("Unsafe backup name")
    if settings.storage_backend == "s3":
        store = _client(settings)
        store.client.delete_object(Bucket=store.bucket, Key=_s3_key(settings, name))
    else:
        path = backup_root(settings) / name
        if path.is_symlink():
            raise ValueError("Symlink refused")
        path.unlink(missing_ok=True)


def checksum(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dump_database(settings, destination):
    url = make_url(settings.database_url)
    if url.get_backend_name() == "sqlite":
        dbfile = url.database
        if not dbfile or dbfile == ":memory:":
            raise RuntimeError("In-memory SQLite cannot be backed up")
        src = sqlite3.connect(dbfile)
        try:
            dst = sqlite3.connect(str(destination))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        return "sqlite3"
    if url.get_backend_name() != "postgresql":
        raise RuntimeError("Unsupported database engine for consistent backup")
    pg_dump = shutil.which("pg_dump")
    if not pg_dump or not os.path.isabs(pg_dump):
        raise RuntimeError("pg_dump must be installed in the backup worker image")
    command = [pg_dump, "--format=custom", "--no-owner", "--no-privileges", "--file", str(destination)]
    if url.host:
        command.extend(["--host", url.host])
    if url.port:
        command.extend(["--port", str(url.port)])
    if url.username:
        command.extend(["--username", url.username])
    if url.database:
        command.extend(["--dbname", url.database])
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = url.password
    subprocess.run(  # noqa: S603 - resolved pg_dump with separate arguments and no shell
        command, check=True, env=env, timeout=3600, capture_output=True
    )
    return "dump"


def create_backup(settings, factory):
    if settings.backup_retention_days < 1:
        raise ValueError("Invalid retention")
    with tempfile.TemporaryDirectory(prefix="packsphere-db-export-") as tmp:
        path = Path(tmp) / "database"
        ext = dump_database(settings, path)
        name = (
            "packsphere-db-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:12]
            + "."
            + ext
        )
        digest, size = checksum(path), path.stat().st_size
        write_file(settings, path, name)
        try:
            with factory.begin() as db:
                row = BackupRecord(filename=name, backend=settings.storage_backend, sha256=digest, size=size)
                db.add(row)
                db.flush()
                ident = row.id
        except Exception:
            delete_file(settings, name)
            raise
    return ident


def cleanup(settings, factory, *, dry_run=True, now=None):
    if settings.backup_retention_days < 1:
        raise ValueError("Invalid retention")
    limit = (now or datetime.now(timezone.utc)) - timedelta(days=settings.backup_retention_days)
    with factory() as db:
        candidates = [
            r.id
            for r in db.scalars(select(BackupRecord).where(BackupRecord.state == "ready"))
            if r.created_at
            and (r.created_at.replace(tzinfo=timezone.utc) if r.created_at.tzinfo is None else r.created_at) < limit
        ]
    if dry_run:
        return candidates
    removed = []
    for ident in candidates:
        with factory.begin() as db:
            row = db.get(BackupRecord, ident)
            if row and row.state == "ready":
                delete_file(settings, row.filename)
                db.delete(row)
                removed.append(ident)
    return removed


def verify_backup(settings, row):
    with read_file(settings, row.filename) as file:
        return file.stat().st_size == row.size and checksum(file) == row.sha256


def replicate_backup(settings, filename, *, transport=None):
    """Copy a verified backup to configured HTTPS peers; peers never gain DB write access.

    At-least-once transport: re-sending the same named, checksummed backup is safe.
    Production HA requires DB streaming replication, fencing and independent failover.
    """
    import json
    import urllib.request
    import urllib.parse

    peers = json.loads(settings.backup_peer_urls)
    if not isinstance(peers, list) or not peers:
        return []
    if not settings.backup_peer_token or len(settings.backup_peer_token) < 32:
        raise ValueError("Backup peer token must contain at least 32 characters")
    # Keep one descriptor pinned for hashing and all peers, including temporary S3 downloads.
    with read_file(settings, filename) as path, path.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        results = []
        opener = transport or urllib.request.build_opener(NoRedirect).open
        for peer in peers:
            parsed = urllib.parse.urlsplit(peer)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path not in ("", "/")
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("Backup peers require a bare HTTPS origin")
            url = peer.rstrip("/") + "/api/replication/backups/" + filename
            stream.seek(0)
            request = http_request(
                url,
                data=stream,
                method="PUT",
                headers={
                    "Authorization": "Bearer " + settings.backup_peer_token,
                    "X-PackSphere-SHA256": digest,
                    "Content-Length": str(size),
                    "Content-Type": "application/octet-stream",
                },
            )
            with opener(request, timeout=120) as response:
                if response.status not in (200, 201):
                    raise RuntimeError("Backup replica rejected")
            results.append(peer)
        return results
