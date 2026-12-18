from datetime import timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, Tenant, User, StorageReservation
from packsphere.reservations import reserve, utcnow, stats
from packsphere.reservation_worker import sweep


def test_expiration_dry_run_batches_and_tenant_isolation(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "reservations.sqlite"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    now = utcnow()
    with factory() as db:
        db.add_all(
            [
                User(id=1, username="u", password_hash="x"),
                Tenant(id=1, slug="a", owner_id=1, quota_bytes=1000),
                Tenant(id=2, slug="b", owner_id=1, quota_bytes=1000),
            ]
        )
        db.commit()
        reserve(db, 1, None, 200, "one", now=now - timedelta(hours=3), ttl_seconds=30)
        reserve(db, 1, None, 300, "two", now=now - timedelta(hours=3), ttl_seconds=30)
        reserve(db, 2, None, 400, "three", now=now - timedelta(hours=3), ttl_seconds=30)
        reserve(db, 1, None, 100, "active", now=now)
        db.commit()
    preview = sweep(factory, now=now, tenant_id=1, dry_run=True)
    assert preview["expired"] == 2 and preview["bytes_released"] == 500
    with factory() as db:
        assert stats(db, 1, now)["reserved_bytes"] == 100
        assert db.query(StorageReservation).filter_by(state="reserved").count() == 4
    one = sweep(factory, now=now, tenant_id=1, limit=1)
    assert one["expired"] == 1
    assert sweep(factory, now=now, tenant_id=1)["expired"] == 1
    assert sweep(factory, now=now)["expired"] == 1
    assert sweep(factory, now=now)["expired"] == 0
    with factory() as db:
        assert stats(db, 1, now)["reserved_bytes"] == 100
        assert db.query(StorageReservation).filter_by(state="expired").count() == 3
    engine.dispose()


def test_invalid_arguments(tmp_path):
    from pytest import raises

    for value in [0, -1, True, 10001]:
        with raises(ValueError):
            sweep(lambda: None, limit=value)
    with raises(ValueError):
        sweep(lambda: None, tenant_id=0)
