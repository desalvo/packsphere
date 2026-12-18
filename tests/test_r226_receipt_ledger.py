import copy
import pytest
from test_billing_receipts import db, draft
from packsphere.billing_review import transition
from packsphere.billing_receipts import record, digest
from packsphere.billing_receipt_ledger import page, verify_page


def test_tenant_ledger_pagination_and_offline_verification(db):
    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="eur-1", amount_minor=100)
    first = page(db, 1, limit=1)
    assert verify_page(first) and first["count"] == 1
    assert first["totals_by_currency"] == {"EUR": 100}
    watermark = first["through_id"]
    record(db, 1, did, actor_id=1, reference="usd-1", amount_minor=200, currency="USD")
    assert page(db, 1, through_id=watermark)["count"] == 1
    pages = page(db, 1, limit=1)
    last = page(db, 1, limit=1, after_id=pages["next_after_id"], through_id=pages["through_id"])
    assert verify_page(last) and last["totals_by_currency"] == {"USD": 200}
    assert page(db, 2)["items"] == []


def test_offline_rejects_rehashed_mutations(db):
    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="r1", amount_minor=120)
    original = page(db, 1)
    for change in ("amount", "tenant", "cursor", "total", "flag"):
        document = copy.deepcopy(original)
        if change == "amount":
            document["items"][0]["amount_minor"] += 1
        if change == "tenant":
            document["items"][0]["tenant_id"] = 2
        if change == "cursor":
            document["next_after_id"] = 100
        if change == "total":
            document["totals_by_currency"]["EUR"] += 1
        if change == "flag":
            document["verified_payment"] = True
        document["sha256"] = digest({k: v for k, v in document.items() if k != "sha256"})
        with pytest.raises(ValueError):
            verify_page(document)


def test_rejects_invalid_cursors(db):
    for kwargs in ({"limit": 501}, {"after_id": True}, {"through_id": -1}, {"after_id": 2, "through_id": 1}):
        with pytest.raises(ValueError):
            page(db, 1, **kwargs)
