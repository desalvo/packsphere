import hashlib
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, User, Tenant
from packsphere.publication_journal import begin
from packsphere.publication_recovery_worker import sweep


def test_recovery_fairness_with_both_formats(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add(User(id=1, username="admin", password_hash="x"))
        session.add(Tenant(id=1, slug="example", owner_id=1))
        for index in range(5):
            blob = f"oci {index}".encode()
            digest = hashlib.sha256(blob).hexdigest()
            row = begin(session, 1, f"oci-monolithic:fair-{index}", digest, len(blob), repository="releases")
            row.updated_at = datetime.now(timezone.utc) - timedelta(hours=2)
            path = tmp_path / "oci" / "1" / "releases" / "blobs" / "sha256" / digest
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
        session.commit()
    report = sweep(factory, tmp_path, limit=4, age_seconds=3600, dry_run=False)
    assert report["budgets"] == {"generic": 2, "oci": 2}
    assert report["committed"] == 2
    assert report["scanned"] <= 4
    followup = sweep(factory, tmp_path, limit=4, age_seconds=3600, dry_run=False)
    assert followup["committed"] == 2


def test_only_one_format_receives_full_budget(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    report = sweep(factory, tmp_path, limit=7, include_generic=False)
    assert report["budgets"] == {"oci": 7}
    assert report["scanned"] == 0


def test_odd_budget_is_bounded(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    report = sweep(factory, tmp_path, limit=5)
    assert sum(report["budgets"].values()) == 5
    assert min(report["budgets"].values()) >= 2
