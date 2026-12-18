import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from packsphere.db import Base, Tenant, User, PublicationIntent, LedgerEvent, OutboxEvent
from packsphere.oci_metering_reconcile import reconcile


def setup(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    digest = hashlib.sha256(b"hello").hexdigest()
    p = tmp_path / "oci" / "1" / "example" / "blobs" / "sha256" / digest
    p.parent.mkdir(parents=True)
    p.write_bytes(b"hello")
    with Session(engine) as db:
        db.add(User(id=1, username="owner", password_hash="x"))
        db.add(Tenant(id=1, slug="t", owner_id=1))
        db.add(
            PublicationIntent(
                id="intent1",
                tenant_id=1,
                operation_key="oci-monolithic:abc",
                repository="example",
                digest=digest,
                size=5,
                state="committed",
                updated_at=datetime.now(timezone.utc) - timedelta(hours=2),
            )
        )
        db.commit()
    return engine, p


def test_dry_run_apply_and_idempotent(tmp_path):
    engine, _ = setup(tmp_path)
    with Session(engine) as db:
        report = reconcile(db, tmp_path)
        assert report["eligible"] == 1 and report["posted"] == 0
        assert db.scalar(select(func.count()).select_from(LedgerEvent)) == 0
        assert reconcile(db, tmp_path, apply=True)["posted"] == 1
        db.commit()
        assert reconcile(db, tmp_path, apply=True)["posted"] == 0
        assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 1


def test_digest_mismatch_never_bills(tmp_path):
    engine, path = setup(tmp_path)
    path.write_bytes(b"other")
    with Session(engine) as db:
        r = reconcile(db, tmp_path, apply=True)
        assert r["items"][0]["condition"] == "digest_mismatch"
        assert db.scalar(select(func.count()).select_from(LedgerEvent)) == 0


def test_symlink_never_bills(tmp_path):
    engine, path = setup(tmp_path)
    data = path.read_bytes()
    path.unlink()
    target = tmp_path / "elsewhere"
    target.write_bytes(data)
    path.symlink_to(target)
    with Session(engine) as db:
        r = reconcile(db, tmp_path, apply=True)
        assert r["items"][0]["condition"] == "unsafe_or_missing_directory"
        assert db.scalar(select(func.count()).select_from(LedgerEvent)) == 0
