"""Durable publication-intent journal and conservative crash assessment.

This journal is usable by publishing workflows; recovery never deletes storage.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import stat
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import PublicationIntent, Artifact, make_engine, session_factory
from .config import Settings
from .oci_metering_key import journal_upload_key
from .usage_metering import record
from .writer_fencing import guard_transaction

SHA = re.compile(r"[0-9a-f]{64}\Z")
REPOSITORY = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*(?:/[a-z0-9]+(?:[._-][a-z0-9]+)*)*\Z")
STATES = ("prepared", "stored", "committed", "failed")


def begin(
    session: Session, tenant_id: int, key: str, digest: str, size: int, *, repository: str | None = None
) -> PublicationIntent:
    """Record intent before external storage writes; caller MUST commit before writing."""
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Invalid tenant")
    if not isinstance(key, str) or not 1 <= len(key) <= 128 or any(ord(c) < 32 for c in key):
        raise ValueError("Invalid idempotency key")
    if not isinstance(digest, str) or not SHA.fullmatch(digest):
        raise ValueError("Invalid SHA-256")
    if type(size) is not int or size < 0:
        raise ValueError("Invalid content size")
    if repository is not None and (
        not isinstance(repository, str) or len(repository) > 255 or not REPOSITORY.fullmatch(repository)
    ):
        raise ValueError("Invalid OCI repository")
    existing = session.scalar(
        select(PublicationIntent).where(
            PublicationIntent.tenant_id == tenant_id, PublicationIntent.operation_key == key
        )
    )
    if existing:
        if existing.digest != digest or existing.size != size or existing.repository != repository:
            raise ValueError("Idempotency conflict")
        return existing
    item = PublicationIntent(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        operation_key=key,
        digest=digest,
        size=size,
        repository=repository,
        state="prepared",
        updated_at=datetime.now(timezone.utc),
    )
    session.add(item)
    session.flush()
    return item


def change_state(session: Session, tenant_id: int, operation_id: str, state: str) -> PublicationIntent:
    if state not in STATES:
        raise ValueError("Invalid publication state")
    item = session.scalar(
        select(PublicationIntent).where(PublicationIntent.id == operation_id, PublicationIntent.tenant_id == tenant_id)
    )
    if item is None:
        raise LookupError("Publication not found")
    if item.state == state:
        return item
    if (
        state
        not in {
            "prepared": {"stored", "failed"},
            "stored": {"committed", "failed"},
            "failed": set(),
            "committed": set(),
        }[item.state]
    ):
        raise ValueError("Invalid publication transition")
    item.state = state
    item.updated_at = datetime.now(timezone.utc)
    session.flush()
    return item


def recovery_candidates(
    session: Session,
    root: Path,
    *,
    tenant_id: int | None = None,
    older_than_seconds: int = 3600,
    limit: int = 1000,
    now=None,
):
    """Conservative read-only classification. A candidate is NEVER automatically deleted."""
    if type(older_than_seconds) is not int or older_than_seconds < 0:
        raise ValueError("Invalid age")
    if type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid limit")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id <= 0):
        raise ValueError("Invalid tenant")
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=older_than_seconds)
    query = select(PublicationIntent).where(PublicationIntent.state.in_(["prepared", "stored"]))
    if tenant_id is not None:
        query = query.where(PublicationIntent.tenant_id == tenant_id)
    query = (
        query.where(PublicationIntent.updated_at <= cutoff)
        .order_by(PublicationIntent.updated_at, PublicationIntent.id)
        .limit(limit + 1)
    )
    candidates = []
    records = list(session.scalars(query))
    for item in records[:limit]:
        updated = item.updated_at.replace(tzinfo=timezone.utc) if item.updated_at.tzinfo is None else item.updated_at
        if updated > cutoff:
            continue
        folder = Path(root) / str(item.tenant_id)
        path = folder / item.digest
        if folder.is_symlink() or path.is_symlink():
            condition = "unsafe_path"
        elif not path.is_file():
            condition = "object_absent"
        elif path.stat().st_size != item.size:
            condition = "size_mismatch"
        else:
            condition = "object_present_unverified"
        candidates.append(
            {
                "id": item.id,
                "tenant_id": item.tenant_id,
                "state": item.state,
                "digest": item.digest,
                "size": item.size,
                "condition": condition,
                "action": "manual_review",
            }
        )
    return {"candidates": candidates, "truncated": len(records) > limit, "read_only": True}


def recover_verified_artifacts(
    session: Session,
    root: Path,
    *,
    tenant_id: int | None = None,
    older_than_seconds: int = 3600,
    limit: int = 1000,
    dry_run: bool = True,
    now=None,
):
    """Finalize only proven committed generic artifacts; never create/delete storage.

    Requires an existing matching database Artifact, a safe regular POSIX file,
    matching length and digest, and an old nonterminal generic-artifact intent.
    OCI intents are intentionally excluded because their repository identity is
    not yet persisted in the journal.
    """
    if type(dry_run) is not bool:
        raise ValueError("Invalid dry-run flag")
    if type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid limit")
    if type(older_than_seconds) is not int or older_than_seconds < 0:
        raise ValueError("Invalid age")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id <= 0):
        raise ValueError("Invalid tenant")
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=older_than_seconds)
    query = select(PublicationIntent).where(
        PublicationIntent.state.in_(["prepared", "stored"]), PublicationIntent.operation_key.like("artifact:%")
    )
    if tenant_id is not None:
        query = query.where(PublicationIntent.tenant_id == tenant_id)
    query = (
        query.where(PublicationIntent.updated_at <= cutoff)
        .order_by(PublicationIntent.updated_at, PublicationIntent.id)
        .limit(limit)
    )
    if not dry_run:
        query = query.with_for_update(skip_locked=True)
    details = []
    for intent in session.scalars(query):
        last_update = intent.updated_at
        if last_update.tzinfo is None:
            last_update = last_update.replace(tzinfo=timezone.utc)
        if last_update > cutoff:
            continue
        outcome = "manual_review"
        folder = Path(root) / str(intent.tenant_id)
        file = folder / intent.digest
        metadata = session.scalar(
            select(Artifact.id)
            .where(
                Artifact.tenant_id == intent.tenant_id, Artifact.sha256 == intent.digest, Artifact.size == intent.size
            )
            .limit(1)
        )
        if metadata is None:
            outcome = "metadata_missing"
        elif folder.is_symlink() or file.is_symlink():
            outcome = "unsafe_path"
        else:
            try:
                fd = os.open(file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
            except (OSError, ValueError):
                outcome = "file_missing_or_unreadable"
            else:
                try:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode):
                        outcome = "not_regular_file"
                    elif info.st_size != intent.size:
                        outcome = "size_mismatch"
                    else:
                        digest = hashlib.sha256()
                        with os.fdopen(os.dup(fd), "rb") as stream:
                            for block in iter(lambda: stream.read(1024 * 1024), b""):
                                digest.update(block)
                        outcome = "verified" if digest.hexdigest() == intent.digest else "digest_mismatch"
                finally:
                    os.close(fd)
        if outcome == "verified" and not dry_run:
            if intent.state == "prepared":
                change_state(session, intent.tenant_id, intent.id, "stored")
            change_state(session, intent.tenant_id, intent.id, "committed")
        details.append(
            {
                "id": intent.id,
                "tenant_id": intent.tenant_id,
                "condition": outcome,
                "would_commit": outcome == "verified",
                "committed": outcome == "verified" and not dry_run,
            }
        )
    return {
        "dry_run": dry_run,
        "scanned": len(details),
        "verified": sum(i["would_commit"] for i in details),
        "committed": sum(i["committed"] for i in details),
        "items": details,
    }


def finish_oci(session, intent):
    """Finalize a verified blob and usage pair in the caller's single transaction."""
    event_key = journal_upload_key(session, intent)
    if intent.state == "prepared":
        change_state(session, intent.tenant_id, intent.id, "stored")
    change_state(session, intent.tenant_id, intent.id, "committed")
    return record(session, intent.tenant_id, event_key, "upload_bytes", intent.size)


def recover_verified_oci(
    session: Session,
    root: Path,
    *,
    tenant_id: int | None = None,
    older_than_seconds: int = 3600,
    limit: int = 1000,
    dry_run: bool = True,
    now=None,
):
    """Commit only provably published POSIX OCI blobs, without deleting or creating data.

    Legacy rows without a repository are not eligible. Never trust a symbolic
    link in any ancestor; use O_NOFOLLOW and inode identity before hashing.
    """
    if type(dry_run) is not bool or type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid recovery options")
    if type(older_than_seconds) is not int or older_than_seconds < 0:
        raise ValueError("Invalid age")
    if tenant_id is not None and (type(tenant_id) is not int or tenant_id <= 0):
        raise ValueError("Invalid tenant")
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=older_than_seconds)
    query = select(PublicationIntent).where(
        PublicationIntent.state.in_(["prepared", "stored"]), PublicationIntent.operation_key.like("oci-%")
    )
    if tenant_id is not None:
        query = query.where(PublicationIntent.tenant_id == tenant_id)
    query = (
        query.where(PublicationIntent.updated_at <= cutoff)
        .order_by(PublicationIntent.updated_at, PublicationIntent.id)
        .limit(limit)
    )
    if not dry_run:
        query = query.with_for_update(skip_locked=True)
    details = []
    for intent in session.scalars(query):
        updated = intent.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if updated > cutoff:
            continue
        outcome = "repository_unknown"
        repo = intent.repository
        if repo is not None and REPOSITORY.fullmatch(repo) and len(repo) <= 255 and SHA.fullmatch(intent.digest):
            base = Path(root) / "oci" / str(intent.tenant_id)
            folder = base.joinpath(*repo.split("/"))
            parent = folder / "blobs" / "sha256"
            obj = parent / intent.digest
            paths = [Path(root), Path(root) / "oci", base]
            current = base
            for piece in repo.split("/"):
                current = current / piece
                paths.append(current)
            paths.extend([folder / "blobs", parent])
            if any(path.is_symlink() or not path.is_dir() for path in paths) or obj.is_symlink():
                outcome = "unsafe_or_missing_directory"
            else:
                try:
                    fd = os.open(obj, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
                except OSError:
                    outcome = "file_missing_or_unreadable"
                else:
                    try:
                        info = os.fstat(fd)
                        if not stat.S_ISREG(info.st_mode):
                            outcome = "not_regular_file"
                        elif info.st_size != intent.size:
                            outcome = "size_mismatch"
                        else:
                            sha = hashlib.sha256()
                            with os.fdopen(os.dup(fd), "rb") as reader:
                                for part in iter(lambda: reader.read(1024 * 1024), b""):
                                    sha.update(part)
                            outcome = "verified" if sha.hexdigest() == intent.digest else "digest_mismatch"
                    finally:
                        os.close(fd)
        if outcome == "verified" and not dry_run:
            finish_oci(session, intent)
        details.append(
            {
                "id": intent.id,
                "tenant_id": intent.tenant_id,
                "repository": repo,
                "condition": outcome,
                "would_commit": outcome == "verified",
                "committed": outcome == "verified" and not dry_run,
            }
        )
    return {
        "dry_run": dry_run,
        "scanned": len(details),
        "verified": sum(x["would_commit"] for x in details),
        "committed": sum(x["committed"] for x in details),
        "items": details,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description="Read-only publication journal recovery report")
    p.add_argument("--tenant-id", type=int)
    p.add_argument("--age-seconds", type=int, default=3600)
    p.add_argument("--limit", type=int, default=1000)
    p.add_argument("--apply-verified", action="store_true", help="Finalize only verified artifacts or OCI blobs")
    p.add_argument("--dry-run", action="store_true", help="Preview verified recovery without mutation")
    p.add_argument("--oci", action="store_true", help="Recover verified OCI blobs using persisted repository identity")
    args = p.parse_args(argv)
    settings = Settings()
    backend = settings.storage_backend.lower()
    if backend not in ("local", "posix", "nfs", "cephfs") and not (backend == "s3" and args.oci):
        p.error("POSIX-only recovery report")
    factory = session_factory(make_engine(settings))
    with factory() as session:
        guard_transaction(session, dry_run=not args.apply_verified or args.dry_run)
        if args.apply_verified or args.dry_run or args.oci:
            report = (recover_verified_oci if args.oci else recover_verified_artifacts)(
                session,
                Path(settings.storage_root),
                tenant_id=args.tenant_id,
                older_than_seconds=args.age_seconds,
                limit=args.limit,
                dry_run=not args.apply_verified or args.dry_run,
            )
            if args.apply_verified and not args.dry_run:
                session.commit()
        else:
            report = recovery_candidates(
                session,
                Path(settings.storage_root),
                tenant_id=args.tenant_id,
                older_than_seconds=args.age_seconds,
                limit=args.limit,
            )
    print(json.dumps(report, indent=2, sort_keys=True))
    if "candidates" in report:
        return 2 if report["candidates"] else 0
    # Exit nonzero when stale intents could not safely be reconciled.
    return 2 if any(not item["would_commit"] for item in report["items"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
