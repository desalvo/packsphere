import pytest
from packsphere import oci_layout_verify
from packsphere.billing_receipt_ledger import verify_pages


def test_ledger_iterable_is_single_pass():
    from packsphere.billing_receipts import digest

    payload = dict(
        schema="packsphere.billing.receipt-ledger.v1",
        tenant_id=1,
        after_id=0,
        through_id=0,
        count=0,
        next_after_id=None,
        totals_by_currency={},
        items=[],
        verified_payment=False,
        non_fiscal=True,
    )
    payload["sha256"] = digest(payload)
    result = verify_pages(iter([payload]))
    assert result["verified"] and result["pages"] == 1
    with pytest.raises(ValueError):
        verify_pages(iter([payload, payload]))
    with pytest.raises(ValueError):
        verify_pages(iter([]))


def test_oci_replaced_child_is_detected(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()

    def replace(path, tag):
        path.rename(tmp_path / "old")
        path.mkdir()
        return {"valid": True, "root_digest": "sha256:ok"}

    monkeypatch.setattr(oci_layout_verify, "verify", replace)
    result = oci_layout_verify.verify_batch(tmp_path)
    assert not result["valid"]
    assert "replaced" in result["layouts"][0]["error"]
