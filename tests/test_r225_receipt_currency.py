"""Regression for mixed-currency manual receipts and preview non-locking."""

from test_billing_batch import ready, entries
from packsphere.billing_receipts import record_batch, reconcile, preview_batch
from sqlalchemy import event


def test_mixed_currency_does_not_publish_misleading_minor_total(ready):
    db, did, sha = ready
    batch = entries()
    batch[1]["currency"] = "USD"
    record_batch(db, 1, did, actor_id=1, entries=batch, expected_review_sha256=sha)
    result = reconcile(db, 1, did)
    assert result["recorded_minor"] is None
    assert result["totals_by_currency"] == {"EUR": 123, "USD": 456}
    assert result["verified_payment"] is False


def test_single_currency_totals_and_digest_remain_consistent(ready):
    db, did, sha = ready
    record_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    result = reconcile(db, 1, did)
    assert result["recorded_minor"] == 579
    assert result["totals_by_currency"] == {"EUR": 579}
    from packsphere.billing_receipts import digest

    signed = dict(result)
    expected = signed.pop("sha256")
    assert digest(signed) == expected


def test_preview_does_not_take_write_row_lock(ready):
    db, did, sha = ready
    statements = []
    event.listen(
        db.bind, "before_cursor_execute", lambda conn, cursor, stmt, params, ctx, many: statements.append(stmt)
    )
    preview_batch(db, 1, did, actor_id=1, entries=entries(), expected_review_sha256=sha)
    assert not any("FOR UPDATE" in query.upper() for query in statements)
