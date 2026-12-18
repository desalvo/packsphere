"""Storage snapshot metering and ledger read-model regressions."""

from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant, Artifact, LedgerEvent, OutboxEvent
from packsphere.storage_metering import sample_hour, storage_bytes
from packsphere.outbox import validate_usage_event
from test_core import client, auth


def test_hourly_snapshot_replay_with_changed_usage(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    root = tmp_path / "store"
    with Session(engine) as db:
        user = User(username="snapshot", password_hash="not-a-real-password")
        db.add(user)
        db.flush()
        db.add(Tenant(slug="snap", owner_id=user.id))
        db.flush()
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "snap"))
        db.add(Artifact(tenant_id=tenant.id, name="one", sha256="0" * 64, size=10))
        db.commit()
        assert storage_bytes(db, root, tenant.id) == 10
        hour = datetime(2026, 10, 22, 10, 35, tzinfo=timezone(timedelta(hours=2)))
        assert sample_hour(db, root, hour)["recorded"] == 1
        blob = root / "oci" / str(tenant.id) / "proj" / "blobs" / "sha256" / ("a" * 64)
        blob.parent.mkdir(parents=True)
        blob.write_bytes(b"1234567")
        assert storage_bytes(db, root, tenant.id) == 17
        again = sample_hour(db, root, hour)
        assert again["recorded"] == 0 and again["already_recorded"] == 1
        assert sample_hour(db, root, hour + timedelta(hours=1))["recorded"] == 1
        entries = db.scalars(select(LedgerEvent).order_by(LedgerEvent.id)).all()
        assert [a.quantity for a in entries] == [10, 17]
        assert [a.unit for a in entries] == ["byte_hours", "byte_hours"]
        outbox = db.scalars(select(OutboxEvent).order_by(OutboxEvent.id)).all()
        assert len(outbox) == 2
        for entry in outbox:
            validate_usage_event(db, entry)


def test_snapshot_requires_timezone(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        try:
            sample_hour(db, tmp_path, datetime(2026, 1, 1))
        except ValueError:
            pass
        else:
            assert False, "naive hour accepted"


def test_usage_endpoint_exposes_ledger_totals(client):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "r307usage"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/r307usage/artifacts/demo", headers=headers, files={"file": ("demo", b"hello")}
        ).status_code
        == 201
    )
    result = client.get("/api/tenants/r307usage/usage", headers=headers)
    assert result.status_code == 200, result.text
    assert result.json()["ledger_totals"]["upload_bytes"] == 5
    assert result.json()["storage_bytes"] == 5
