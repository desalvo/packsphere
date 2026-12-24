"""One logical storage definition and a backwards-compatible upload event projection."""

from pathlib import Path

from sqlalchemy import func, select

from .db import Artifact, LedgerEvent, Usage
from .oci_storage_inventory import blob_bytes


def storage_breakdown(db, root: Path | None, tenant_id: int) -> dict[str, int]:
    """Each named artifact consumes logical bytes, each repository blob counts once."""
    files = db.scalar(select(func.sum(Artifact.size)).where(Artifact.tenant_id == tenant_id)) or 0
    oci = blob_bytes(Path(root) / "oci" / str(tenant_id)) if root is not None else 0
    return {"artifact_bytes": int(files), "oci_blob_bytes": oci}


def storage_bytes(db, root: Path | None, tenant_id: int) -> int:
    return sum(storage_breakdown(db, root, tenant_id).values())


def upload_events(tenant_id):
    """Include OCI without duplicating CI/file rows or counting manual adjustments.

    Existing Usage IDs remain positive. Negative ledger IDs distinguish OCI
    events even when the two tables have overlapping primary keys.
    """
    artifacts = select(Usage.id, Usage.kind, Usage.bytes, Usage.reference, Usage.created_at).where(
        Usage.tenant_id == tenant_id
    )
    oci = select(
        -LedgerEvent.id, LedgerEvent.kind, LedgerEvent.quantity, LedgerEvent.event_key, LedgerEvent.created_at
    ).where(
        LedgerEvent.tenant_id == tenant_id,
        LedgerEvent.kind == "upload_bytes",
        LedgerEvent.event_key.startswith("oci-upload:") | LedgerEvent.event_key.startswith("oci-upload-v2:"),
    )
    return artifacts.union_all(oci).subquery()
