"""Stable OCI upload usage keys, bounded for PostgreSQL ledger/outbox columns."""

from __future__ import annotations

import hashlib


def oci_upload_key(tenant_id: int, repository: str, digest: str) -> str:
    """Preserve legacy short keys; hash long identities without losing uniqueness.

    ``digest`` is the 64 hex-character SHA-256 hex digest (without sha256:).
    The original identity is UTF-8 encoded before hashing to avoid ambiguity.
    """
    if type(tenant_id) is not int or tenant_id < 1:
        raise ValueError("Invalid tenant")
    if not isinstance(repository, str) or not repository:
        raise ValueError("Invalid repository")
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid SHA-256 digest")
    legacy = f"oci-upload:{tenant_id}:{repository}:{digest}"
    if len(legacy) <= 143:
        return legacy
    encoded = f"{tenant_id}:{len(repository.encode('utf-8'))}:{repository}:{digest}".encode("utf-8")
    return "oci-upload-v2:" + hashlib.sha256(encoded).hexdigest()


def journal_upload_key(session, intent):
    """Deduplicate retries until a verified GC closes the current lifetime."""
    from sqlalchemy import select
    from .db import OCIUploadOwner, PublicationIntent

    base = oci_upload_key(intent.tenant_id, intent.repository, intent.digest)
    previous = session.scalar(
        select(PublicationIntent.id)
        .where(
            PublicationIntent.tenant_id == intent.tenant_id,
            PublicationIntent.repository == intent.repository,
            PublicationIntent.digest == intent.digest,
            PublicationIntent.state == "removed",
        )
        .limit(1)
    )
    if previous is None:
        return base
    owner = session.get(OCIUploadOwner, base)
    if owner is None:
        raise ValueError("Recreated blob has no durable ownership")
    return "oci-upload-v2:" + hashlib.sha256(f"{base}:{owner.intent_id}".encode()).hexdigest()
