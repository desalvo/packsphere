import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from packsphere.db import Base, User, Tenant
from packsphere.publication_journal import begin
from packsphere.publication_recovery_worker import sweep


def _setup(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add(User(id=1, username="admin", password_hash="x"))
        session.add(Tenant(id=1, slug="example", owner_id=1))
        session.commit()
    return factory


def test_scheduler_preview_apply_and_idempotence(tmp_path):
    factory = _setup(tmp_path)
    data = b"OCI published"
    digest = hashlib.sha256(data).hexdigest()
    with factory() as session:
        row = begin(session, 1, "oci-monolithic:scheduled", digest, len(data), repository="release")
        row.updated_at = datetime.now(timezone.utc) - timedelta(hours=3)
        session.commit()
    parent = tmp_path / "oci" / "1" / "release" / "blobs" / "sha256"
    parent.mkdir(parents=True)
    (parent / digest).write_bytes(data)
    preview = sweep(factory, tmp_path, age_seconds=3600, dry_run=True)
    assert preview["verified"] == 1 and preview["committed"] == 0
    applied = sweep(factory, tmp_path, age_seconds=3600, dry_run=False)
    assert applied["committed"] == 1 and applied["unresolved"] == 0
    assert sweep(factory, tmp_path, age_seconds=3600, dry_run=False)["committed"] == 0


def test_scheduler_preserves_unverifiable_items(tmp_path):
    factory = _setup(tmp_path)
    with factory() as session:
        item = begin(session, 1, "oci-monolithic:missing", hashlib.sha256(b"foo").hexdigest(), 3, repository="release")
        item.updated_at = datetime.now(timezone.utc) - timedelta(hours=3)
        session.commit()
    out = sweep(factory, tmp_path, age_seconds=3600, dry_run=False, include_generic=False)
    assert out["unresolved"] == 1 and out["committed"] == 0


@pytest.mark.parametrize(
    "kw",
    [
        dict(limit=0),
        dict(limit=True),
        dict(age_seconds=0),
        dict(tenant_id=-1),
        dict(include_generic=False, include_oci=False),
    ],
)
def test_scheduler_invalid_config_rejected(tmp_path, kw):
    factory = _setup(tmp_path)
    with pytest.raises(ValueError):
        sweep(factory, tmp_path, **kw)
