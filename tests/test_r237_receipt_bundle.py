import json
import os
import pytest
from test_billing_receipts import db, draft
from packsphere.billing_review import transition
from packsphere.billing_receipts import record
from packsphere import receipt_bundle

KEY = b"K" * 32


def test_complete_authenticated_receipt_bundle(db, tmp_path):
    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="a", amount_minor=100)
    record(db, 1, did, actor_id=1, reference="b", amount_minor=200, currency="USD")
    target = tmp_path / "receipts"
    result = receipt_bundle.export(db, target, tenant_id=1, page_size=1, key=KEY)
    assert result["pages"] == 2
    check = receipt_bundle.verify(target, key=KEY, require_authentication=True)
    assert check["totals_by_currency"] == {"EUR": 100, "USD": 200}
    with pytest.raises(ValueError):
        receipt_bundle.verify(target, key=b"X" * 32)
    (target / "page-00000001.json").write_text("{}")
    with pytest.raises((ValueError, OSError)):
        receipt_bundle.verify(target, key=KEY)


def test_reject_incomplete_and_unauthenticated(db, tmp_path):
    target = tmp_path / "empty"
    receipt_bundle.export(db, target, tenant_id=1)
    assert receipt_bundle.verify(target)["count"] == 0
    with pytest.raises(ValueError):
        receipt_bundle.verify(target, require_authentication=True)
    (target / "extra.json").write_text("{}")
    with pytest.raises(ValueError):
        receipt_bundle.verify(target)


def test_reject_symlink_and_missing_page(db, tmp_path):
    target = tmp_path / "bundle"
    receipt_bundle.export(db, target, tenant_id=1, key=KEY)
    page = target / "page-00000000.json"
    content = page.read_bytes()
    page.unlink()
    (tmp_path / "external").write_bytes(content)
    page.symlink_to(tmp_path / "external")
    with pytest.raises((ValueError, OSError)):
        receipt_bundle.verify(target, key=KEY)


def test_invalid_tenant_and_key(db, tmp_path):
    with pytest.raises(ValueError):
        receipt_bundle.export(db, tmp_path / "bad", tenant_id=True)
    with pytest.raises(ValueError):
        receipt_bundle.export(db, tmp_path / "bad", tenant_id=1, key=b"short")
