"""Conservative, opt-in OCI POSIX upload accounting reconciliation.

Only previously journaled, SHA-256 verified blobs are eligible. The operation
never creates, deletes, or repairs storage objects. Default mode is read-only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
from datetime import datetime, timezone, timedelta
from pathlib import Path

from sqlalchemy import select

from .config import Settings
from .db import PublicationIntent, make_engine, session_factory
from .publication_journal import REPOSITORY, SHA
from .usage_metering import record
from .oci_metering_key import oci_upload_key


def reconcile(session, storage_root: Path, *, tenant_id=None, age_seconds=3600, limit=1000, apply=False, now=None):
    if type(apply) is not bool or type(age_seconds) is not int or age_seconds < 0:
        raise ValueError("Invalid reconciliation options")
    if type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid limit")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id <= 0):
        raise ValueError("Invalid tenant")
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=age_seconds)
    query = (
        select(PublicationIntent)
        .where(
            PublicationIntent.repository.is_not(None),
            PublicationIntent.state.in_(["prepared", "stored", "committed"]),
            PublicationIntent.updated_at <= cutoff,
        )
        .order_by(PublicationIntent.updated_at, PublicationIntent.id)
        .limit(limit + 1)
    )
    if tenant_id is not None:
        query = query.where(PublicationIntent.tenant_id == tenant_id)
    if apply:
        query = query.with_for_update(skip_locked=True)
    intents = list(session.scalars(query))
    items = []
    for intent in intents[:limit]:
        repo = intent.repository
        condition = "invalid_journal"
        if (
            isinstance(repo, str)
            and len(repo) <= 255
            and REPOSITORY.fullmatch(repo)
            and isinstance(intent.digest, str)
            and SHA.fullmatch(intent.digest)
            and type(intent.size) is int
            and intent.size >= 0
        ):
            base = Path(storage_root)
            parts = [base, base / "oci", base / "oci" / str(intent.tenant_id)]
            for segment in repo.split("/"):
                parts.append(parts[-1] / segment)
            parts.append(parts[-1] / "blobs")
            parts.append(parts[-1] / "sha256")
            file = parts[-1] / intent.digest
            if any(not p.is_dir() or p.is_symlink() for p in parts) or file.is_symlink():
                condition = "unsafe_or_missing_directory"
            else:
                try:
                    fd = os.open(file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
                except OSError:
                    condition = "file_missing_or_unreadable"
                else:
                    try:
                        info = os.fstat(fd)
                        if not stat.S_ISREG(info.st_mode):
                            condition = "not_regular_file"
                        elif info.st_size != intent.size:
                            condition = "size_mismatch"
                        else:
                            sha = hashlib.sha256()
                            with os.fdopen(os.dup(fd), "rb") as reader:
                                for block in iter(lambda: reader.read(1024 * 1024), b""):
                                    sha.update(block)
                            condition = "verified" if sha.hexdigest() == intent.digest else "digest_mismatch"
                    finally:
                        os.close(fd)
        key = oci_upload_key(intent.tenant_id, repo, intent.digest) if condition == "verified" else None
        posted = False
        if condition == "verified" and apply:
            # Both ledger and outbox are written in this same caller-owned transaction.
            # Existing validated usage records are idempotently left unchanged.
            posted = record(session, intent.tenant_id, key, "upload_bytes", intent.size)
        items.append(
            {
                "id": intent.id,
                "tenant_id": intent.tenant_id,
                "condition": condition,
                "eligible": condition == "verified",
                "posted": posted,
            }
        )
    return {
        "read_only": not apply,
        "scanned": len(items),
        "eligible": sum(i["eligible"] for i in items),
        "posted": sum(i["posted"] for i in items),
        "truncated": len(intents) > limit,
        "items": items,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reconcile verified journaled OCI POSIX upload metering")
    parser.add_argument("--tenant-id", type=int)
    parser.add_argument("--age-seconds", type=int, default=3600)
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--apply", action="store_true", help="Insert missing ledger/outbox usage events")
    args = parser.parse_args(argv)
    settings = Settings()
    if settings.storage_backend.lower() not in ("local", "posix", "nfs", "cephfs"):
        parser.error("POSIX-only accounting reconciliation")
    factory = session_factory(make_engine(settings))
    with factory.begin() as session:
        result = reconcile(
            session,
            Path(settings.storage_root),
            tenant_id=args.tenant_id,
            age_seconds=args.age_seconds,
            limit=args.limit,
            apply=args.apply,
        )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if any(not row["eligible"] for row in result["items"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
