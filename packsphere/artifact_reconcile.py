"""Read-only POSIX artifact/metadata reconciliation after interrupted writes.

Never repairs or deletes objects: a missing database row does not prove that
an object is safe to remove (another transaction may be committing).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import os
import stat
from pathlib import Path
from sqlalchemy import select
from .db import Artifact, ArtifactTrash, Tenant, make_engine, session_factory
from .config import Settings

DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def _inspect_object(directory_fd: int, name: str, *, verify_hash: bool):
    """Read one immutable inode with no pathname re-opening or symlink following."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(name, flags, dir_fd=directory_fd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Non-regular artifact")
        checksum = None
        if verify_hash:
            sha = hashlib.sha256()
            while True:
                block = os.read(fd, 1024 * 1024)
                if not block:
                    break
                sha.update(block)
            checksum = sha.hexdigest()
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise ValueError("Artifact changed while being checked")
        # A replacement of the entry must not be treated as a healthy scan.
        entry = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if (entry.st_dev, entry.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("Artifact pathname changed during inspection")
        return before.st_size, checksum
    finally:
        os.close(fd)


def inspect_tenant(session, root: Path, tenant_id: int, *, verify_hash: bool = True, limit: int = 10000):
    """Read-only bounded tenant POSIX reconciliation; never follows tenant/object links."""
    if type(tenant_id) is not int or tenant_id < 1:
        raise ValueError("Invalid tenant ID")
    if type(limit) is not int or not 1 <= limit <= 100000:
        raise ValueError("Invalid inspection limit")
    rows = list(session.scalars(select(Artifact).where(Artifact.tenant_id == tenant_id)))
    retained = list(session.scalars(select(ArtifactTrash).where(ArtifactTrash.tenant_id == tenant_id)))
    by_digest = {}
    for row in rows + retained:
        by_digest.setdefault(row.sha256, []).append(row)
    issues = []
    scanned = 0
    seen = set()
    truncated = False
    folder = Path(root) / str(tenant_id)
    try:
        # Directory descriptor pins the tenant directory throughout the scan.
        folder_fd = os.open(folder, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        folder_fd = None
    except OSError:
        issues.append({"type": "unsafe_tenant_directory", "tenant_id": tenant_id})
        folder_fd = None
    if folder_fd is not None:
        try:
            names = sorted(os.listdir(folder_fd))
            for name in names:
                if name == "oci" or name.startswith(".incoming-"):
                    continue
                if scanned >= limit:
                    truncated = True
                    break
                scanned += 1
                if not DIGEST.fullmatch(name):
                    # Symlinks and special entries are not safe just because their names differ.
                    try:
                        entry = os.stat(name, dir_fd=folder_fd, follow_symlinks=False)
                        kind = "unsafe_object" if not stat.S_ISREG(entry.st_mode) else "unexpected_entry"
                    except OSError:
                        kind = "unsafe_object"
                    issues.append({"type": kind, "name": name})
                    continue
                seen.add(name)
                try:
                    size, checksum = _inspect_object(folder_fd, name, verify_hash=verify_hash)
                except (OSError, ValueError):
                    issues.append({"type": "unsafe_object", "name": name})
                    continue
                if name not in by_digest:
                    issues.append({"type": "orphan_object", "digest": name})
                if verify_hash and checksum != name:
                    issues.append({"type": "checksum_mismatch", "digest": name})
                for row in by_digest.get(name, []):
                    if size != row.size:
                        issues.append({"type": "size_mismatch", "digest": name, "artifact_id": row.id})
            for digest, refs in sorted(by_digest.items()):
                if not DIGEST.fullmatch(digest):
                    for row in refs:
                        issues.append({"type": "missing_or_unsafe_object", "digest": digest, "artifact_id": row.id})
                    continue
                try:
                    entry = os.stat(digest, dir_fd=folder_fd, follow_symlinks=False)
                    valid = stat.S_ISREG(entry.st_mode)
                except OSError:
                    valid = False
                if not valid:
                    for row in refs:
                        issues.append({"type": "missing_or_unsafe_object", "digest": digest, "artifact_id": row.id})
                elif digest not in seen and not truncated:
                    issues.append({"type": "unscanned_object", "digest": digest})
            # Fail closed when the name no longer points at the pinned tenant directory.
            try:
                entry = folder.lstat()
                held = os.fstat(folder_fd)
                if (entry.st_dev, entry.st_ino) != (held.st_dev, held.st_ino):
                    issues.append({"type": "unsafe_tenant_directory", "tenant_id": tenant_id})
            except OSError:
                issues.append({"type": "unsafe_tenant_directory", "tenant_id": tenant_id})
        finally:
            os.close(folder_fd)
    else:
        for digest, refs in sorted(by_digest.items()):
            for row in refs:
                issues.append({"type": "missing_or_unsafe_object", "digest": digest, "artifact_id": row.id})
    return {
        "tenant_id": tenant_id,
        "referenced": len(rows),
        "retained": len(retained),
        "objects_scanned": scanned,
        "truncated": truncated,
        "issues": issues,
        "healthy": not issues and not truncated,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only PackSphere POSIX artifact reconciliation")
    parser.add_argument("--tenant-id", type=int)
    parser.add_argument("--limit", type=int, default=10000)
    parser.add_argument("--no-hash", action="store_true", help="Check metadata and size only")
    args = parser.parse_args(argv)
    settings = Settings()
    if settings.storage_backend.lower() not in ("local", "posix", "nfs", "cephfs"):
        parser.error("This reconciler supports POSIX storage only")
    engine = make_engine(settings)
    factory = session_factory(engine)
    with factory() as db:
        tenants = (
            list(db.scalars(select(Tenant).where(Tenant.id == args.tenant_id)))
            if args.tenant_id
            else list(db.scalars(select(Tenant)))
        )
        reports = [
            inspect_tenant(db, Path(settings.storage_root), t.id, verify_hash=not args.no_hash, limit=args.limit)
            for t in tenants
        ]
    print(json.dumps({"reports": reports}, indent=2, sort_keys=True))
    return 2 if any(not r["healthy"] for r in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
