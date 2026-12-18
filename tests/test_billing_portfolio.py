from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, Tenant, User, BillingReceiptEvidence
from packsphere.billing_draft_store import create
from packsphere.billing_review import transition
from packsphere.billing_receipts import record
from packsphere.billing_portfolio import portfolio


@pytest.fixture
def sample():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username="operator", password_hash="x"))
        db.add_all([Tenant(id=1, slug="a", owner_id=1), Tenant(id=2, slug="b", owner_id=1)])
        db.commit()

        def draft(tenant, key):
            value, _ = create(
                db,
                tenant,
                key=key,
                slug="a" if tenant == 1 else "b",
                plan="community",
                start=datetime(2026, 1, 1, tzinfo=timezone.utc),
                end=datetime(2026, 2, 1, tzinfo=timezone.utc),
                tax_rate="0",
            )
            return value["id"]

        yield db, draft
    engine.dispose()


def test_paginated_tenant_scoped_watermark_and_digest(sample):
    db, draft = sample
    first = draft(1, "one")
    second = draft(1, "two")
    draft(2, "private")
    p = portfolio(db, 1, limit=1)
    assert p["count"] == 1 and p["items"][0]["draft_id"] == first
    assert p["next_after_id"] == first and p["through_id"] == second
    assert p["sha256"] == portfolio(db, 1, limit=1)["sha256"]
    third = draft(1, "three")
    following = portfolio(db, 1, after_id=first, through_id=p["through_id"])
    assert [x["draft_id"] for x in following["items"]] == [second]
    assert third not in [x["draft_id"] for x in following["items"]]
    assert portfolio(db, 2)["count"] == 1


def test_review_receipt_and_tamper_fail_closed(sample):
    db, draft = sample
    did = draft(1, "settle")
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="bank-reference", amount_minor=120)
    page = portfolio(db, 1)
    assert page["summary"]["recorded_minor"] == 120 and not page["verified_payment"]
    row = db.query(BillingReceiptEvidence).one()
    row.amount_minor = 121
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        portfolio(db, 1)


@pytest.mark.parametrize(
    "kwargs",
    [{"limit": 0}, {"limit": 501}, {"limit": True}, {"after_id": -1}, {"through_id": -1}, {"through_id": True}],
)
def test_invalid_pagination(sample, kwargs):
    db, _ = sample
    with pytest.raises(ValueError):
        portfolio(db, 1, **kwargs)


from packsphere.billing_portfolio import portfolio_snapshot


def test_portfolio_snapshot_complete_and_stable(sample):
    db, draft = sample
    first = draft(1, "snapshot-one")
    second = draft(1, "snapshot-two")
    draft(2, "snapshot-private")
    snapshot = portfolio_snapshot(db, 1, page_size=1)
    assert snapshot["count"] == 2
    assert len(snapshot["pages"]) == 2
    assert snapshot["pages"][0]["after_id"] == 0
    assert snapshot["pages"][1]["after_id"] == first
    assert snapshot["through_id"] == second
    assert snapshot["sha256"] == portfolio_snapshot(db, 1, page_size=1)["sha256"]
    draft(1, "snapshot-three")
    assert portfolio_snapshot(db, 1, through_id=second, page_size=2)["count"] == 2
    assert portfolio_snapshot(db, 2)["count"] == 1
    assert not snapshot["verified_payment"] and not snapshot["fiscal_invoice"]


def test_portfolio_snapshot_fail_closed_on_corruption(sample):
    db, draft = sample
    draft(1, "snap-clean")
    did = draft(1, "snap-corrupt")
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="snap-receipt", amount_minor=50)
    row = db.query(BillingReceiptEvidence).one()
    row.amount_minor += 1
    db.commit()
    with pytest.raises(ValueError, match="integrity"):
        portfolio_snapshot(db, 1, page_size=1)


@pytest.mark.parametrize(
    "kwargs", [{"page_size": 0}, {"page_size": 501}, {"max_records": 0}, {"max_records": True}, {"through_id": True}]
)
def test_portfolio_snapshot_bad_parameters(sample, kwargs):
    db, _ = sample
    with pytest.raises(ValueError):
        portfolio_snapshot(db, 1, **kwargs)


def test_portfolio_snapshot_enforces_size_bound(sample):
    db, draft = sample
    draft(1, "limit-one")
    draft(1, "limit-two")
    with pytest.raises(ValueError, match="maximum"):
        portfolio_snapshot(db, 1, page_size=1, max_records=1)


from copy import deepcopy
from packsphere.billing_portfolio import verify_portfolio_evidence
from packsphere.billing_receipts import digest


def test_offline_portfolio_evidence_roundtrip(sample):
    db, draft = sample
    draft(1, "offline-a")
    draft(1, "offline-b")
    evidence = portfolio_snapshot(db, 1, page_size=1, include_evidence=True)
    verified = verify_portfolio_evidence(evidence)
    assert verified["valid"] and verified["count"] == 2
    assert not verified["verified_payment"]
    assert "evidence_pages" not in portfolio_snapshot(db, 1)


@pytest.mark.parametrize("damage", ["page", "cursor", "aggregate", "tenant", "missing", "claim"])
def test_offline_portfolio_evidence_rejects_tamper(sample, damage):
    db, draft = sample
    draft(1, "offline-first")
    draft(1, "offline-second")
    data = deepcopy(portfolio_snapshot(db, 1, page_size=1, include_evidence=True))
    if damage == "page":
        data["evidence_pages"][0]["summary"]["expected_minor"] += 1
    elif damage == "cursor":
        data["evidence_pages"][0]["next_after_id"] += 100
    elif damage == "aggregate":
        data["summary"]["recorded_minor"] += 1
    elif damage == "tenant":
        data["evidence_pages"][1]["tenant_id"] = 2
    elif damage == "missing":
        data["evidence_pages"].pop()
    else:
        data["verified_payment"] = True
    # An unkeyed digest alone does not authenticate altered evidence.
    if damage in ("aggregate", "claim"):
        data["sha256"] = digest({k: v for k, v in data.items() if k != "sha256"})
    with pytest.raises(ValueError):
        verify_portfolio_evidence(data)
