import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base
from packsphere.jobqueue import enqueue, claim, renew, finish


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'lease.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_rejected_lease_operations_release_transaction(db):
    ident = enqueue(db, "backup", {})
    job = claim(db)
    assert not renew(db, ident, token="wrong")
    assert not db.in_transaction()
    assert not finish(db, ident, token="wrong")
    assert not db.in_transaction()
    assert renew(db, ident, token=job.lease_token)
    assert finish(db, ident, token=job.lease_token)
    assert not finish(db, ident, token=job.lease_token)
    assert not db.in_transaction()


@pytest.mark.parametrize("duration", [0, -1, 86401, 1.0, True, "60", None])
def test_bad_duration_rejected_without_db_mutation(db, duration):
    ident = enqueue(db, "backup", {})
    db.rollback()
    with pytest.raises(ValueError):
        claim(db, lease_seconds=duration)
    assert not db.in_transaction()
    job = claim(db)
    token = job.lease_token
    db.rollback()
    with pytest.raises(ValueError):
        renew(db, ident, token=token, lease_seconds=duration)
    assert not db.in_transaction()
