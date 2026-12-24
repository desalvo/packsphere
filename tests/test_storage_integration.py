"""Integrated storage clocks, deterministic event times and transaction fault injection."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

import pytest
from sqlalchemy import select
from metering_lab import isolated_metering_db
from sqlalchemy.orm import sessionmaker

from packsphere import storage_integration as integration, usage_metering
from packsphere.db import Artifact, LedgerEvent, OutboxEvent, StorageClock, StorageDelta, Tenant, User
from packsphere.storage_metering import sample_current_hour

START = datetime(2026, 9, 2, 8, 15, tzinfo=timezone.utc)


@pytest.fixture
def meter_db(tmp_path):
    with isolated_metering_db(tmp_path) as engine:
        yield engine


@pytest.fixture
def lab(tmp_path, monkeypatch, meter_db):
    engine = meter_db
    factory = sessionmaker(engine, expire_on_commit=False)
    slug = "meter-" + uuid.uuid4().hex
    with factory.begin() as db:
        user = User(username=slug, password_hash="fixture")
        db.add(user)
        db.flush()
        tenant = Tenant(slug=slug, owner_id=user.id)
        db.add(tenant)
        db.flush()
        db.add(Artifact(tenant_id=tenant.id, name="base", sha256="a" * 64, size=10))

    clock = [START]
    monkeypatch.setattr(integration, "lease_now", lambda db: clock[0])
    monkeypatch.setattr(usage_metering, "lease_now", lambda db: clock[0])

    def sample(**kwargs):
        return integration.sample_integrated(factory, tmp_path, **kwargs)

    def upload(size, *, replay=False):
        with factory.begin() as db:
            item = Artifact(tenant_id=tenant.id, name=uuid.uuid4().hex, sha256="b" * 64, size=size)
            db.add(item)
            db.flush()
            key = "artifact-upload:" + str(item.id)
            assert usage_metering.record(db, tenant.id, key, "upload_bytes", size)
            if replay:
                assert not usage_metering.record(db, tenant.id, key, "upload_bytes", size)

    def hours():
        with factory() as db:
            rows = db.scalars(
                select(LedgerEvent)
                .filter_by(tenant_id=tenant.id, kind="storage_byte_hours")
                .order_by(LedgerEvent.event_key)
            ).all()
            assert all(db.scalar(select(OutboxEvent).filter_by(event_key="ledger:" + row.event_key)) for row in rows)
            return [row.quantity for row in rows]

    yield sample, upload, hours, clock, factory, tenant.id


def test_enrollment_full_hours_fraction_carry_and_resume(lab, tmp_path):
    sample, upload, hours, clock, factory, tenant_id = lab
    assert sample(dry_run=True)["enrolled"] == 1
    assert sample()["enrolled"] == 1
    assert sample()["hours"] == 0
    with pytest.raises(ValueError, match="integrated"):
        sample_current_hour(factory, tmp_path)
    upload(2)  # 08:15 enrollment hour. First settlement starts at 09:00 with 12 bytes.
    clock[0] = START.replace(hour=9, minute=30)
    upload(3, replay=True)  # 12 + 1.5 = 13.5 byte-hours.
    clock[0] = START.replace(hour=10, minute=0)
    upload(2)  # A change on the boundary belongs to hour 10.
    clock[0] = START.replace(hour=10, minute=30)
    upload(1)  # 17 + 0.5 + 0.5 carried = 18.
    clock[0] = START.replace(hour=12)
    assert sample(dry_run=True)["hours"] == 3 and not hours()
    assert sample(max_hours=1)["backlogged"] == 1 and hours() == [13]
    assert sample()["hours"] == 2 and hours() == [13, 18, 18]
    assert sample()["hours"] == 0
    with factory() as db:
        assert db.get(StorageClock, tenant_id).remainder == 0
        assert not db.scalars(select(StorageDelta).filter_by(tenant_id=tenant_id)).all()


def test_inventory_drift_blocks_settlement(lab, tmp_path):
    sample, upload, hours, clock, factory, tenant_id = lab
    sample()
    blob = tmp_path / "oci" / str(tenant_id) / "p/blobs/sha256" / ("a" * 64)
    blob.parent.mkdir(parents=True)
    blob.write_bytes(b"abcd")
    clock[0] = START + timedelta(hours=2)
    with pytest.raises(ValueError, match="Untracked"):
        sample()
    assert not hours()


def test_oci_observation_and_interrupted_hour_transaction(lab, tmp_path, monkeypatch):
    sample, upload, hours, clock, factory, tenant_id = lab
    sample()
    blob = tmp_path / "oci" / str(tenant_id) / "p/blobs/sha256" / ("b" * 64)
    blob.parent.mkdir(parents=True)
    blob.write_bytes(b"abcd")
    clock[0] = START.replace(hour=9, minute=15)
    with factory.begin() as db:
        usage_metering.record(db, tenant_id, f"oci-upload:{tenant_id}:p:{blob.name}", "upload_bytes", 4)
    clock[0] = START.replace(hour=11)
    original = integration.record

    def fail(db, *args):
        original(db, *args)
        db.flush()
        raise RuntimeError("interrupted")

    with monkeypatch.context() as override:
        override.setattr(integration, "record", fail)
        with pytest.raises(RuntimeError, match="interrupted"):
            sample()
    assert not hours()
    assert sample()["hours"] == 2 and hours() == [13, 14]


def test_migration_idempotent(lab):
    *_, factory, _ = lab
    migration = (Path(__file__).parents[1] / "migrations/0013_storage_integration.sql").read_text()
    with factory.begin() as db:
        StorageDelta.__table__.drop(db.connection())
        StorageClock.__table__.drop(db.connection())
        for _ in range(2):
            for statement in migration.split(";"):
                if statement.strip():
                    db.connection().exec_driver_sql(statement)
