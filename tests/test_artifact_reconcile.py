"""Read-only crash reconciliation regression tests."""

import hashlib
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Artifact, Tenant, User
from packsphere.artifact_reconcile import inspect_tenant


def test_detects_orphans_missing_corruption_and_unsafe_entries(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add(Tenant(id=1, slug="tenant", owner_id=1))
        a = b"original"
        digest = hashlib.sha256(a).hexdigest()
        missing = hashlib.sha256(b"missing").hexdigest()
        db.add_all(
            [
                Artifact(tenant_id=1, name="corrupt", sha256=digest, size=len(a)),
                Artifact(tenant_id=1, name="missing", sha256=missing, size=7),
            ]
        )
        db.commit()
        folder = tmp_path / "1"
        folder.mkdir()
        (folder / digest).write_bytes(b"changed-more!")
        orphan = hashlib.sha256(b"orphan").hexdigest()
        (folder / orphan).write_bytes(b"orphan")
        (folder / "unsafe").symlink_to(folder / digest)
        report = inspect_tenant(db, tmp_path, 1)
        kinds = {i["type"] for i in report["issues"]}
        assert {
            "checksum_mismatch",
            "size_mismatch",
            "orphan_object",
            "unsafe_object",
            "missing_or_unsafe_object",
        } <= kinds
        assert (folder / orphan).exists()  # inspection must never delete
        assert report["healthy"] is False


def test_healthy_and_bounded_reports(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add(Tenant(id=1, slug="tenant", owner_id=1))
        content = b"123"
        digest = hashlib.sha256(content).hexdigest()
        db.add(Artifact(tenant_id=1, name="ok", sha256=digest, size=3))
        db.commit()
        folder = tmp_path / "1"
        folder.mkdir()
        (folder / digest).write_bytes(content)
        assert inspect_tenant(db, tmp_path, 1)["healthy"]
        report = inspect_tenant(db, tmp_path, 1, limit=1)
        assert report["objects_scanned"] == 1
        for invalid in (0, True, -1):
            try:
                inspect_tenant(db, tmp_path, invalid)
            except ValueError:
                pass
            else:
                raise AssertionError("invalid tenant accepted")
