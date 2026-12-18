"""Complete immutable billing draft retrieval and stable tenant-scoped pagination."""

from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingDraftRecord
from packsphere.billing_draft_store import create, list_drafts, get_draft


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username="owner", password_hash="x"))
        session.add_all([Tenant(id=1, slug="one", owner_id=1), Tenant(id=2, slug="two", owner_id=1)])
        session.commit()
        yield session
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
    )[0]["id"]


def test_page_across_tenants_with_stable_watermark(db):
    first = add(db, 1, "a")
    add(db, 2, "private")
    second = add(db, 1, "b")
    page = list_drafts(db, 1, limit=1)
    assert [r["id"] for r in page["drafts"]] == [first]
    assert page["has_more"] and page["next_after_id"] == first and page["through_id"] == second
    later = add(db, 1, "c")
    final = list_drafts(db, 1, after_id=page["next_after_id"], through_id=page["through_id"])
    assert [r["id"] for r in final["drafts"]] == [second]
    assert not final["has_more"] and final["next_after_id"] is None
    assert later not in [r["id"] for r in final["drafts"]]
    assert len(list_drafts(db, 2)["drafts"]) == 1


def test_lookup_is_tenant_isolated_and_integrity_checked(db):
    did = add(db, 1, "one")
    assert get_draft(db, 1, did)["id"] == did
    assert get_draft(db, 2, did) is None
    assert get_draft(db, 1, did + 1000) is None
    row = db.get(BillingDraftRecord, did)
    row.payload_json = row.payload_json.replace("NON_FISCAL_PREVIEW", "FISCAL_INVOICE")
    db.flush()
    with pytest.raises(ValueError, match="integrity"):
        get_draft(db, 1, did)
    with pytest.raises(ValueError, match="integrity"):
        list_drafts(db, 1)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 501},
        {"limit": True},
        {"after_id": -1},
        {"after_id": True},
        {"through_id": -1},
        {"through_id": True},
    ],
)
def test_reject_invalid_pagination(db, params):
    with pytest.raises(ValueError, match="pagination"):
        list_drafts(db, 1, **params)


def test_empty_and_invalid_draft_identifier(db):
    assert list_drafts(db, 1) == {"drafts": [], "count": 0, "through_id": 0, "next_after_id": None, "has_more": False}
    for val in (0, -1, True):
        with pytest.raises(ValueError, match="identifier"):
            get_draft(db, 1, val)


from test_core import client  # noqa: F401


def test_http_draft_lifecycle(client):
    from test_core import auth

    h = auth(client)
    for slug in ("draftone", "drafttwo"):
        assert client.post("/api/tenants", headers=h, json={"slug": slug}).status_code == 201
    parameters = "?start=2026-01-01T00:00:00Z&end=2026-02-01T00:00:00Z"
    create_url = "/api/tenants/draftone/billing/drafts" + parameters
    first = client.post(create_url, headers={**h, "Idempotency-Key": "first"})
    assert first.status_code == 201, first.text
    fid = first.json()["id"]
    assert client.post(create_url, headers={**h, "Idempotency-Key": "first"}).json()["created"] is False
    second = client.post(create_url, headers={**h, "Idempotency-Key": "second"})
    assert second.status_code == 201, second.text
    page = client.get("/api/tenants/draftone/billing/drafts?limit=1", headers=h)
    assert page.status_code == 200, page.text
    data = page.json()
    assert data["drafts"][0]["id"] == fid and data["has_more"]
    assert (
        client.get(
            "/api/tenants/draftone/billing/drafts",
            headers=h,
            params={"after_id": data["next_after_id"], "through_id": data["through_id"]},
        ).json()["drafts"][0]["id"]
        == second.json()["id"]
    )
    assert client.get(f"/api/tenants/draftone/billing/drafts/{fid}", headers=h).status_code == 200
    assert client.get(f"/api/tenants/drafttwo/billing/drafts/{fid}", headers=h).status_code == 404
    assert client.get("/api/tenants/draftone/billing/drafts?limit=0", headers=h).status_code == 422
    assert client.get(f"/api/tenants/draftone/billing/drafts/{fid}").status_code == 401
