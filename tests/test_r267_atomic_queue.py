"""Transactional queue admission, rollback and legacy behavior."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue, enqueue_in_transaction


@pytest.fixture
def engine():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_transactional_enqueue_commit(engine):
    with Session(engine) as db:
        with db.begin():
            job_id = enqueue_in_transaction(db, "mirror", {"name": "r267"})
            assert job_id
        assert db.get(GlobalJob, job_id).status == "queued"


def test_transactional_enqueue_rolls_back(engine):
    with Session(engine) as db:
        with pytest.raises(RuntimeError):
            with db.begin():
                job_id = enqueue_in_transaction(db, "mirror", {"name": "cancel"})
                raise RuntimeError("business change failed")
        assert db.get(GlobalJob, job_id) is None


def test_legacy_enqueue_commits(engine):
    with Session(engine) as db:
        job_id = enqueue(db, "backup", {})
    with Session(engine) as db:
        assert db.get(GlobalJob, job_id).kind == "backup"


@pytest.mark.parametrize("payload", [{"x": float("nan")}, {"x": "a" * 70000}])
def test_reject_invalid_payload_before_insertion(engine, payload):
    with Session(engine) as db:
        with db.begin():
            with pytest.raises(ValueError):
                enqueue_in_transaction(db, "mirror", payload)
        assert db.scalars(select(GlobalJob)).all() == []


def test_job_and_audit_share_commit_and_rollback(engine):
    from packsphere.audit import append_in_business_transaction
    from packsphere.db import AuditRecord

    with Session(engine) as db:
        with pytest.raises(RuntimeError):
            with db.begin():
                enqueue_in_transaction(db, "backup", {})
                append_in_business_transaction(
                    db, actor_id=None, action="backup.schedule", resource="/api/jobs", method="POST", status_code=202
                )
                raise RuntimeError("business rollback")
    with Session(engine) as db:
        assert db.scalars(select(GlobalJob)).all() == []
        assert db.scalars(select(AuditRecord)).all() == []
        db.rollback()  # end the implicit transaction opened by read assertions
        with db.begin():
            enqueue_in_transaction(db, "backup", {})
            append_in_business_transaction(
                db, actor_id=None, action="backup.schedule", resource="/api/jobs", method="POST", status_code=202
            )
    with Session(engine) as db:
        assert len(db.scalars(select(GlobalJob)).all()) == 1
        assert len(db.scalars(select(AuditRecord)).all()) == 1
