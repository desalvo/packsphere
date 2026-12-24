"""Safe, bounded POSIX OCI stale-session recovery, independent of the web API.

S3 registry sweeps require a coordinated registry checkout.
"""

from __future__ import annotations

import argparse
import signal
import threading
import fcntl
from functools import wraps
import json
import logging
import os
import re
import time
import uuid
from pathlib import Path

from .config import Settings
from .oci import SESSION_MAX_AGE_SECONDS, durable_directory_sync
from .writer_fencing import WriterFenceBusy, configured_writer

MAX_RECOVERABLE_BYTES = 1024**4

LOG = logging.getLogger(__name__)
SHA_NAME = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")


def _fenced_cleanup(operation):
    """Cover both CLI and direct callers, including creation of upload locks."""

    @wraps(operation)
    def guarded(root, *, dry_run=True, **options):
        with configured_writer(dry_run=dry_run) as verify:
            return operation(root, dry_run=dry_run, verify=verify, **options)

    return guarded


@_fenced_cleanup
def sweep(
    root: Path,
    *,
    dry_run: bool = True,
    limit: int = 1000,
    now: float | None = None,
    max_age_seconds: int = SESSION_MAX_AGE_SECONDS,
    tenant_id: int | None = None,
    repository: str | None = None,
    max_reclaim_bytes: int | None = None,
    verify=None,
) -> dict:
    """Sweep bounded number of expired upload sessions across tenants and repos.

    Active jobs are protected by nonblocking flock plus a second mtime check.
    Never traverse symlinked tenant, repository or uploads directories.
    """
    if not 1 <= limit <= 100000:
        raise ValueError("limit must be between 1 and 100000")
    if not 60 <= max_age_seconds <= 365 * 86400:
        raise ValueError("max_age_seconds out of range")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id < 1):
        raise ValueError("tenant_id must be a positive integer")
    if repository is not None and (not isinstance(repository, str) or not SHA_NAME.fullmatch(repository)):
        raise ValueError("invalid repository name")
    if max_reclaim_bytes is not None and (
        type(max_reclaim_bytes) is not int or not 1 <= max_reclaim_bytes <= MAX_RECOVERABLE_BYTES
    ):
        raise ValueError("max_reclaim_bytes out of range")
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a boolean")
    now = time.time() if now is None else now
    if not isinstance(now, (float, int)) or not __import__("math").isfinite(now):
        raise ValueError("now must be a finite timestamp")
    result = {
        "dry_run": dry_run,
        "scanned": 0,
        "eligible": 0,
        "deleted": 0,
        "reclaimed_bytes": 0,
        "eligible_bytes": 0,
        "busy": 0,
        "errors": 0,
        "limit_reached": False,
        "bytes_limit_reached": False,
        "skipped_budget": 0,
        "tenant_filter": tenant_id,
        "repository_filter": repository,
    }
    base = root / "oci"
    if base.is_symlink():
        raise ValueError("unsafe OCI root")
    if not base.exists():
        return result
    if not base.is_dir():
        raise ValueError("OCI root is not a directory")
    for tenant in sorted(base.iterdir()):
        if tenant.is_symlink() or not tenant.is_dir() or not tenant.name.isdecimal():
            continue
        if tenant_id is not None and tenant.name != str(tenant_id):
            continue
        for repo in sorted(tenant.iterdir()):
            if repo.is_symlink() or not repo.is_dir() or not SHA_NAME.fullmatch(repo.name):
                continue
            if repository is not None and repo.name != repository:
                continue
            uploads = repo / "uploads"
            if uploads.is_symlink() or not uploads.is_dir():
                continue
            for part in sorted(uploads.iterdir()):
                if part.is_symlink() or not part.name.endswith(".part") or not part.is_file():
                    continue
                try:
                    uuid.UUID(part.name[:-5])
                except ValueError:
                    continue
                if result["scanned"] >= limit:
                    result["limit_reached"] = True
                    return result
                result["scanned"] += 1
                try:
                    stat = part.stat()
                    if now - stat.st_mtime <= max_age_seconds:
                        continue
                    lock = uploads / (part.name[:-5] + ".lock")
                    if lock.is_symlink():
                        result["errors"] += 1
                        continue
                    # O_NOFOLLOW prevents a symlink swap during opening the lock.
                    # Preview mode must not create lock files in the storage root.
                    if dry_run and not lock.exists():
                        # Report an estimate only; no lock is created in preview mode.
                        # An operator must treat dry-run eligibility as non-binding.
                        if part.is_symlink() or not part.is_file():
                            continue
                        current = part.stat()
                        if now - current.st_mtime <= max_age_seconds or current.st_ino != stat.st_ino:
                            continue
                        if (
                            max_reclaim_bytes is not None
                            and result["eligible_bytes"] + current.st_size > max_reclaim_bytes
                        ):
                            result["bytes_limit_reached"] = True
                            result["skipped_budget"] += 1
                            continue
                        result["eligible"] += 1
                        result["eligible_bytes"] += current.st_size
                        continue
                    if not dry_run:
                        verify()
                    fd = os.open(
                        lock, (os.O_RDWR if dry_run else os.O_CREAT | os.O_RDWR) | getattr(os, "O_NOFOLLOW", 0), 0o600
                    )
                    with os.fdopen(fd, "rb+") as handle:
                        try:
                            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            result["busy"] += 1
                            continue
                        if part.is_symlink() or not part.is_file():
                            continue
                        current = part.stat()
                        if now - current.st_mtime <= max_age_seconds or current.st_ino != stat.st_ino:
                            continue
                        if (
                            max_reclaim_bytes is not None
                            and result["eligible_bytes"] + current.st_size > max_reclaim_bytes
                        ):
                            result["bytes_limit_reached"] = True
                            result["skipped_budget"] += 1
                            continue
                        result["eligible"] += 1
                        result["eligible_bytes"] += current.st_size
                        if not dry_run:
                            # Open without following symlinks and verify the target inode.
                            probe_fd = os.open(part, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                            try:
                                probe = os.fstat(probe_fd)
                                if (
                                    not __import__("stat").S_ISREG(probe.st_mode)
                                    or probe.st_ino != current.st_ino
                                    or probe.st_dev != current.st_dev
                                ):
                                    result["errors"] += 1
                                    continue
                                if now - probe.st_mtime <= max_age_seconds:
                                    continue
                            finally:
                                os.close(probe_fd)
                            verify()
                            part.unlink()
                            durable_directory_sync(part.parent)
                            result["deleted"] += 1
                            result["reclaimed_bytes"] += current.st_size
                except OSError:
                    result["errors"] += 1
    return result


@_fenced_cleanup
def sweep_staging(
    root: Path,
    *,
    dry_run: bool = True,
    limit: int = 1000,
    now: float | None = None,
    max_age_seconds: int = SESSION_MAX_AGE_SECONDS,
    tenant_id: int | None = None,
    repository: str | None = None,
    max_reclaim_bytes: int | None = None,
    verify=None,
) -> dict:
    """Reclaim abandoned OCI *monolithic* staging files without touching published blobs.

    Monolithic writers hold flock on the open staging file. A nonblocking exclusive
    lock and a second fstat under O_NOFOLLOW prevent deleting active writers.
    """
    import math
    import stat as statmod

    if not isinstance(dry_run, bool) or type(limit) is not int or not 1 <= limit <= 100000:
        raise ValueError("invalid staging sweep options")
    if type(max_age_seconds) is not int or not 60 <= max_age_seconds <= 365 * 86400:
        raise ValueError("max_age_seconds out of range")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id < 1):
        raise ValueError("tenant_id must be positive")
    if repository is not None and (not isinstance(repository, str) or not SHA_NAME.fullmatch(repository)):
        raise ValueError("invalid repository")
    if max_reclaim_bytes is not None and (
        type(max_reclaim_bytes) is not int or not 1 <= max_reclaim_bytes <= MAX_RECOVERABLE_BYTES
    ):
        raise ValueError("invalid reclaim limit")
    now = time.time() if now is None else now
    if isinstance(now, bool) or not isinstance(now, (float, int)) or not math.isfinite(now):
        raise ValueError("invalid timestamp")
    result = {
        "dry_run": dry_run,
        "scanned": 0,
        "eligible": 0,
        "deleted": 0,
        "eligible_bytes": 0,
        "reclaimed_bytes": 0,
        "busy": 0,
        "errors": 0,
        "skipped_budget": 0,
        "limit_reached": False,
    }
    base = root / "oci"
    if base.is_symlink():
        raise ValueError("unsafe OCI root")
    if not base.exists():
        return result
    if not base.is_dir():
        raise ValueError("invalid OCI root")
    for tenant in sorted(base.iterdir()):
        if tenant.is_symlink() or not tenant.is_dir() or not tenant.name.isdecimal():
            continue
        if tenant_id is not None and tenant.name != str(tenant_id):
            continue
        for repo in sorted(tenant.iterdir()):
            if repo.is_symlink() or not repo.is_dir() or not SHA_NAME.fullmatch(repo.name):
                continue
            if repository is not None and repo.name != repository:
                continue
            parent = repo / "blobs"
            store = parent / "sha256"
            if parent.is_symlink() or store.is_symlink() or not store.is_dir():
                continue
            for path in sorted(store.iterdir()):
                if not re.fullmatch(r"\.upload-[a-zA-Z0-9_-]+", path.name) or path.is_symlink() or not path.is_file():
                    continue
                if result["scanned"] >= limit:
                    result["limit_reached"] = True
                    return result
                result["scanned"] += 1
                try:
                    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
                    with os.fdopen(fd, "rb") as handle:
                        try:
                            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            result["busy"] += 1
                            continue
                        info = os.fstat(handle.fileno())
                        if not statmod.S_ISREG(info.st_mode) or now - info.st_mtime <= max_age_seconds:
                            continue
                        current = path.lstat()
                        if (
                            not statmod.S_ISREG(current.st_mode)
                            or (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino)
                            or now - current.st_mtime <= max_age_seconds
                        ):
                            continue
                        if (
                            max_reclaim_bytes is not None
                            and result["eligible_bytes"] + info.st_size > max_reclaim_bytes
                        ):
                            result["skipped_budget"] += 1
                            continue
                        result["eligible"] += 1
                        result["eligible_bytes"] += info.st_size
                        if not dry_run:
                            verify()
                            path.unlink()
                            durable_directory_sync(path.parent)
                            result["deleted"] += 1
                            result["reclaimed_bytes"] += info.st_size
                except OSError:
                    result["errors"] += 1
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Safely clean up expired POSIX OCI upload sessions")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--interval-hours", type=int, default=24)
    parser.add_argument("--limit", type=int, default=10000)
    parser.add_argument("--age-hours", type=int, default=24)
    parser.add_argument("--tenant-id", type=int, default=None)
    parser.add_argument("--repository", default=None)
    parser.add_argument("--max-reclaim-mib", type=int, default=None)
    parser.add_argument("--staging", action="store_true", help="Also reclaim stale monolithic OCI upload staging files")
    args = parser.parse_args(argv)
    if not 1 <= args.interval_hours <= 720:
        parser.error("interval-hours must be between 1 and 720")
    if not 1 <= args.age_hours <= 8760:
        parser.error("age-hours must be between 1 and 8760")
    if not 1 <= args.limit <= 100000:
        parser.error("limit must be between 1 and 100000")
    if args.tenant_id is not None and args.tenant_id < 1:
        parser.error("tenant-id must be positive")
    if args.repository is not None and not SHA_NAME.fullmatch(args.repository):
        parser.error("repository must be a valid OCI name")
    if args.max_reclaim_mib is not None and not 1 <= args.max_reclaim_mib <= 1024**2:
        parser.error("max-reclaim-mib must be 1..1048576")
    settings = Settings()
    if settings.storage_backend == "s3" and getattr(settings, "registry_backend", "posix") != "s3":
        parser.error("S3-native OCI cleanup is not supported by this POSIX worker")
    logging.basicConfig(level=logging.INFO)
    stop = threading.Event()
    handlers = {}
    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            handlers[sig] = signal.getsignal(sig)
            signal.signal(sig, lambda _sig, _frame: stop.set())
        while not stop.is_set():
            try:
                from .registry_store import worker_checkout

                with worker_checkout(settings, write=not args.dry_run):
                    report = sweep(
                        Path(settings.storage_root),
                        dry_run=args.dry_run,
                        limit=args.limit,
                        max_age_seconds=args.age_hours * 3600,
                        tenant_id=args.tenant_id,
                        repository=args.repository,
                        max_reclaim_bytes=args.max_reclaim_mib * 1024**2 if args.max_reclaim_mib is not None else None,
                    )
                    LOG.info("OCI maintenance: %s", json.dumps(report, sort_keys=True))
                    if args.staging:
                        staging = sweep_staging(
                            Path(settings.storage_root),
                            dry_run=args.dry_run,
                            limit=args.limit,
                            max_age_seconds=args.age_hours * 3600,
                            tenant_id=args.tenant_id,
                            repository=args.repository,
                            max_reclaim_bytes=args.max_reclaim_mib * 1024**2
                            if args.max_reclaim_mib is not None
                            else None,
                        )
                        LOG.info("OCI staging maintenance: %s", json.dumps(staging, sort_keys=True))
                        report["errors"] += staging["errors"]
            except WriterFenceBusy:
                if args.once:
                    raise
                LOG.info("OCI cleanup deferred during coordinated capture")
                stop.wait(30)
                continue
            if report["errors"]:
                LOG.error("OCI maintenance encountered %s errors", report["errors"])
                if args.once:
                    raise SystemExit(1)
            if args.once:
                return
            stop.wait(args.interval_hours * 3600)

    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    main()
