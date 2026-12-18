import hashlib
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant, Artifact
from packsphere.publication_journal import begin, recover_verified_artifacts


def test_verified_recovery_only_after_metadata_and_checksum(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add(Tenant(id=1, slug="sample", owner_id=1))
        db.commit()
        data = b"recoverable durable artifact"
        sha = hashlib.sha256(data).hexdigest()
        item = begin(db, 1, "artifact:test", sha, len(data))
        db.commit()
        kwargs = dict(older_than_seconds=0)
        assert recover_verified_artifacts(db, tmp_path, **kwargs)["committed"] == 0
        folder = tmp_path / "1"
        folder.mkdir()
        file = folder / sha
        file.write_bytes(data)
        assert recover_verified_artifacts(db, tmp_path, **kwargs)["items"][0]["condition"] == "metadata_missing"
        db.add(Artifact(tenant_id=1, name="foo", sha256=sha, size=len(data)))
        db.commit()
        assert recover_verified_artifacts(db, tmp_path, **kwargs)["verified"] == 1
        assert item.state == "prepared"
        assert recover_verified_artifacts(db, tmp_path, dry_run=False, **kwargs)["committed"] == 1
        db.commit()
        db.refresh(item)
        assert item.state == "committed"
        assert recover_verified_artifacts(db, tmp_path, dry_run=False, **kwargs)["committed"] == 0


def test_recovery_keeps_corrupt_and_oci_intents(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="admin", password_hash="x"))
        db.add(Tenant(id=1, slug="sample", owner_id=1))
        db.commit()
        digest = hashlib.sha256(b"ok").hexdigest()
        artifact = begin(db, 1, "artifact:bad", digest, 2)
        oci = begin(db, 1, "oci-monolithic:abc", digest, 2)
        db.add(Artifact(tenant_id=1, name="bad", sha256=digest, size=2))
        db.commit()
        folder = tmp_path / "1"
        folder.mkdir()
        (folder / digest).write_bytes(b"no")
        report = recover_verified_artifacts(db, tmp_path, older_than_seconds=0, dry_run=False)
        assert report["committed"] == 0
        assert report["items"][0]["condition"] == "digest_mismatch"
        assert artifact.state == oci.state == "prepared"
        assert recover_verified_artifacts(db, tmp_path, older_than_seconds=3600)["scanned"] == 0
