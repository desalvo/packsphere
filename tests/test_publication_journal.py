import hashlib
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User
from packsphere.publication_journal import begin, change_state, recovery_candidates


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username="admin", password_hash="x"))
        session.add_all([Tenant(id=1, slug="one", owner_id=1), Tenant(id=2, slug="two", owner_id=1)])
        session.commit()
        yield session


def test_lifecycle_idempotency_and_recovery(db, tmp_path):
    digest = hashlib.sha256(b"hello").hexdigest()
    item = begin(db, 1, "upload-1", digest, 5)
    db.commit()
    assert begin(db, 1, "upload-1", digest, 5).id == item.id
    with pytest.raises(ValueError, match="conflict"):
        begin(db, 1, "upload-1", digest, 6)
    assert recovery_candidates(db, tmp_path, older_than_seconds=0)["candidates"][0]["condition"] == "object_absent"
    folder = tmp_path / "1"
    folder.mkdir()
    (folder / digest).write_bytes(b"hello")
    assert (
        recovery_candidates(db, tmp_path, older_than_seconds=0)["candidates"][0]["condition"]
        == "object_present_unverified"
    )
    change_state(db, 1, item.id, "stored")
    change_state(db, 1, item.id, "committed")
    db.commit()
    assert recovery_candidates(db, tmp_path, older_than_seconds=0)["candidates"] == []
    with pytest.raises(ValueError):
        change_state(db, 1, item.id, "failed")


def test_failures_tenant_isolation_unsafe_and_cutoff(db, tmp_path):
    digest = hashlib.sha256(b"a").hexdigest()
    one = begin(db, 1, "a", digest, 1)
    two = begin(db, 2, "b", digest, 1)
    db.commit()
    assert len(recovery_candidates(db, tmp_path, tenant_id=2, older_than_seconds=0)["candidates"]) == 1
    with pytest.raises(LookupError):
        change_state(db, 2, one.id, "stored")
    (tmp_path / "1").symlink_to(tmp_path / "2", target_is_directory=True)
    assert (
        recovery_candidates(db, tmp_path, tenant_id=1, older_than_seconds=0)["candidates"][0]["condition"]
        == "unsafe_path"
    )
    assert recovery_candidates(db, tmp_path, older_than_seconds=86400)["candidates"] == []
    for invalid in (True, -1, 0):
        with pytest.raises(ValueError):
            recovery_candidates(db, tmp_path, limit=invalid)
    with pytest.raises(ValueError):
        begin(db, 1, "bad", digest.upper(), 1)
    with pytest.raises(ValueError):
        change_state(db, 1, one.id, "unknown")
    assert two.id != one.id
