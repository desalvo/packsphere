import csv
import hashlib
import io
from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingDraftRecord
from packsphere.billing_draft_store import create
from packsphere.billing_statement import statement


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="admin", password_hash="x"))
        s.add_all([Tenant(id=1, slug="one", owner_id=1), Tenant(id=2, slug="two", owner_id=1)])
        s.commit()
        yield s
    engine.dispose()


def add(db, tenant, key):
    return create(
        db,
        tenant,
        key=key,
        slug="one" if tenant == 1 else "two",
        plan="community",
        start=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end=datetime(2026, 2, 1, tzinfo=timezone.utc),
        tax_rate="0",
    )


def test_export_isolation_digest_watermark(db):
    first, _ = add(db, 1, "a")
    add(db, 2, "secret")
    old = statement(db, 1)
    add(db, 1, "b")
    pinned = statement(db, 1, through_id=old["through_id"])
    assert pinned == old
    assert statement(db, 1)["count"] == 2
    assert old["count"] == 1 and old["fiscal"] is False and old["payable"] is False
    assert hashlib.sha256(old["data"]).hexdigest() == old["sha256"]
    rows = list(csv.DictReader(io.StringIO(old["data"].decode())))
    assert len(rows) == 1 and rows[0]["id"] == str(first["id"])
    assert "secret" not in old["data"].decode()


def test_corrupted_record_refuses_whole_export(db):
    record, _ = add(db, 1, "a")
    db.get(BillingDraftRecord, record["id"]).document_sha256 = "f" * 64
    with pytest.raises(ValueError, match="integrity"):
        statement(db, 1)


@pytest.mark.parametrize("value", [-1, True, "3", 1.5])
def test_invalid_watermark(db, value):
    with pytest.raises(ValueError):
        statement(db, 1, through_id=value)


def test_empty_export_is_stable(db):
    a = statement(db, 1)
    assert a == statement(db, 1) and a["count"] == 0
