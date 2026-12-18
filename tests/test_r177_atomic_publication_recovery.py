"""Recovery sweep cannot partially commit two journal families."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, Tenant, User
import packsphere.publication_recovery_worker as worker


def test_second_family_failure_rolls_back_first(tmp_path, monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add(User(id=1, username="operator", password_hash="x"))
        session.add(Tenant(id=1, slug="before", owner_id=1))
        session.commit()

    def update_generic(session, root, **kw):
        session.get(Tenant, 1).slug = "after"
        session.flush()
        return dict(scanned=1, verified=1, committed=1, items=[])

    def failed_oci(session, root, **kw):
        raise RuntimeError("remote journal verification failed")

    monkeypatch.setattr(worker, "recover_verified_artifacts", update_generic)
    monkeypatch.setattr(worker, "recover_verified_oci", failed_oci)
    with pytest.raises(RuntimeError, match="verification failed"):
        worker.sweep(factory, tmp_path, limit=4, dry_run=False)
    with factory() as session:
        assert session.get(Tenant, 1).slug == "before"


def test_both_families_commit_together(tmp_path, monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add(User(id=1, username="operator", password_hash="x"))
        session.add(Tenant(id=1, slug="before", owner_id=1))
        session.commit()

    def update_generic(session, root, **kw):
        session.get(Tenant, 1).slug = "after"
        return dict(scanned=1, verified=1, committed=1, items=[])

    def update_oci(session, root, **kw):
        assert session.get(Tenant, 1).slug == "after"
        return dict(scanned=1, verified=1, committed=1, items=[])

    monkeypatch.setattr(worker, "recover_verified_artifacts", update_generic)
    monkeypatch.setattr(worker, "recover_verified_oci", update_oci)
    result = worker.sweep(factory, tmp_path, limit=4, dry_run=False)
    assert result["committed"] == 2
    with factory() as session:
        assert session.get(Tenant, 1).slug == "after"
