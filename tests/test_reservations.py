from datetime import timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, Tenant, User, StorageReservation
from packsphere.reservations import reserve, transition, cleanup, stats, ReservationError, utcnow


@pytest.fixture
def session(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "reservation.sqlite"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    with factory() as db:
        db.add(User(id=1, username="alice", password_hash="x", quota_bytes=700))
        db.add(User(id=2, username="bob", password_hash="x", quota_bytes=None))
        db.add(Tenant(id=1, slug="one", owner_id=1, quota_bytes=900))
        db.add(Tenant(id=2, slug="two", owner_id=2, quota_bytes=100))
        db.commit()
        yield db
    engine.dispose()


def test_tenant_and_user_limits_and_idempotency(session):
    a = reserve(session, 1, 1, 500, "upload-1")
    assert reserve(session, 1, 1, 500, "upload-1").id == a.id
    with pytest.raises(ReservationError, match="different parameters"):
        reserve(session, 1, 1, 100, "upload-1")
    with pytest.raises(ReservationError, match="User quota"):
        reserve(session, 1, 1, 250, "upload-2")
    b = reserve(session, 1, 2, 350, "upload-2")
    assert stats(session, 1) == {"active_count": 2, "reserved_bytes": 850}
    with pytest.raises(ReservationError, match="Tenant quota"):
        reserve(session, 1, 2, 100, "upload-3")
    assert transition(session, b.id, 1, "cancelled").state == "cancelled"
    assert transition(session, b.id, 1, "cancelled").state == "cancelled"
    with pytest.raises(ReservationError, match="terminal"):
        transition(session, b.id, 1, "committed")
    assert transition(session, a.id, 1, "committed").state == "committed"
    assert stats(session, 1)["reserved_bytes"] == 0


def test_reject_invalid_and_cross_tenant(session):
    for value in (0, -1, True, 1.2):
        with pytest.raises(ReservationError):
            reserve(session, 1, 1, value, "k")
    with pytest.raises(ReservationError):
        reserve(session, 1, 1, 10, "")
    with pytest.raises(ReservationError):
        reserve(session, 1, 1, 10, "k", 29)
    with pytest.raises(ReservationError):
        reserve(session, 1, 55, 10, "k")
    row = reserve(session, 1, 1, 50, "valid")
    with pytest.raises(ReservationError, match="not found"):
        transition(session, row.id, 2, "cancelled")
    with pytest.raises(ReservationError, match="Invalid reservation"):
        transition(session, row.id, 1, "unknown")


def test_cleanup_expired(session):
    now = utcnow()
    expired = reserve(session, 1, 1, 100, "old", now=now - timedelta(hours=1), ttl_seconds=30)
    fresh = reserve(session, 1, 1, 200, "new", now=now)
    assert cleanup(session, tenant_id=1, now=now) == 1
    assert expired.state == "expired"
    assert fresh.state == "reserved"
    assert stats(session, 1, now)["reserved_bytes"] == 200
    assert cleanup(session, tenant_id=1, now=now) == 0


def test_expiry_blocks_commit(session):
    now = utcnow()
    row = reserve(session, 2, 2, 90, "expire", now=now - timedelta(hours=1), ttl_seconds=60)
    with pytest.raises(ReservationError, match="expired"):
        transition(session, row.id, 2, "committed", now=now)


def test_global_user_quota_accounts_for_other_tenant_reservations(session):
    session.get(Tenant, 2).quota_bytes = 900
    first = reserve(session, 1, 1, 600, "tenant-one")
    with pytest.raises(ReservationError, match="User quota"):
        reserve(session, 2, 1, 101, "tenant-two")
    second = reserve(session, 2, 1, 100, "tenant-two")
    assert second.bytes_reserved == 100
    transition(session, first.id, 1, "cancelled")
    third = reserve(session, 1, 1, 600, "tenant-one-again")
    assert third.bytes_reserved == 600


def test_global_cleanup_expires_all_tenants_without_touching_live_reservations(session):
    now = utcnow()
    session.get(Tenant, 2).quota_bytes = 900
    old_one = reserve(session, 1, 1, 40, "expired-one", now=now - timedelta(hours=2), ttl_seconds=60)
    old_two = reserve(session, 2, 2, 50, "expired-two", now=now - timedelta(hours=2), ttl_seconds=60)
    live = reserve(session, 1, 1, 20, "live", now=now)
    assert cleanup(session, now=now) == 2
    assert old_one.state == old_two.state == "expired"
    assert live.state == "reserved"
    assert cleanup(session, now=now) == 0
