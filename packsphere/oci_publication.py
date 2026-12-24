"""One OCI write transaction per blob, under the router's tenant filesystem lock."""

from contextlib import contextmanager
import uuid

from fastapi import HTTPException

from . import audit
from .db import OCIUploadOwner, PublicationIntent
from .oci_metering_key import oci_upload_key
from .oci_lifecycle import verify_writer
from .publication_journal import begin, finish_oci
from .reservations import lock_tenant, lock_user, reserve, transition


@contextmanager
def publish_blob(factory, root, tenant_id, project, digest, size, operation_key, target, uploader_id):
    """Persist the prospective owner before rename, then commit admission and usage together.

    A retry of an existing blob keeps its original owner. Legacy blobs without
    trustworthy attribution remain tenant-only. A missing, previously committed
    blob needs operator recovery instead of an implicit transfer of ownership.
    """
    event_key = oci_upload_key(tenant_id, project, digest)
    new_blob = not target.exists()
    with factory.begin() as db:
        intent = begin(db, tenant_id, operation_key, digest, size, repository=project)
        if intent.state not in ("prepared", "committed"):
            raise HTTPException(409, "OCI publication journal has conflicting state")
        intent_id = intent.id
        if new_blob:
            owner = db.get(OCIUploadOwner, event_key)
            if owner is None:
                db.add(OCIUploadOwner(event_key=event_key, intent_id=intent_id, user_id=uploader_id))
            else:
                prior = db.get(PublicationIntent, owner.intent_id)
                if prior is None or prior.state != "prepared":
                    raise HTTPException(409, "Missing published OCI blob requires recovery")
                # An earlier attempt ended before rename. No bytes are charged.
                owner.intent_id, owner.user_id = intent_id, uploader_id

    with factory.begin() as db:
        row = None
        if new_blob and size:
            row = reserve(db, tenant_id, uploader_id, size, "oci:" + uuid.uuid4().hex, storage_root=root)
        else:
            lock_user(db, uploader_id)
            lock_tenant(db, tenant_id)
        intent = db.get(PublicationIntent, intent_id, with_for_update=True)
        verify_writer(db, tenant_id, uploader_id)
        yield  # POSIX rename and fsync. Any failure leaves the prepared entry.
        if row is not None:
            transition(db, row.id, tenant_id, "committed")
        finish_oci(db, intent)
        audit.append_in_business_transaction(
            db,
            actor_id=uploader_id,
            tenant_id=tenant_id,
            action="oci.blob.upload",
            resource="/v2/{slug}/{project}/blobs/uploads/",
            method="PUT" if operation_key.startswith("oci-resumable:") else "POST",
            status_code=201,
        )
