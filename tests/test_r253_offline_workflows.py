import copy
import json
import pytest
from packsphere import oci_layout_verify
from packsphere.billing_receipt_ledger import verify_pages
from packsphere.receipt_ledger_verify_cli import main as receipt_main


def test_batch_oci_reports_all_and_failure(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()

    def fake_verify(path, tag):
        if path.name == "b":
            raise ValueError("bad OCI layout")
        return {"valid": True, "root_digest": "sha256:ok"}

    monkeypatch.setattr(oci_layout_verify, "verify", fake_verify)
    result = oci_layout_verify.verify_batch(tmp_path)
    assert result["checked"] == 2 and not result["valid"]
    assert [row["name"] for row in result["layouts"]] == ["a", "b"]
    assert oci_layout_verify.main([str(tmp_path), "--batch"]) == 1


def test_batch_oci_rejects_symlink_and_overlimit(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "a", target_is_directory=True)
    with pytest.raises(ValueError):
        oci_layout_verify.verify_batch(tmp_path)
    (tmp_path / "link").unlink()
    (tmp_path / "b").mkdir()
    with pytest.raises(ValueError):
        oci_layout_verify.verify_batch(tmp_path, max_layouts=1)


def test_receipt_pages_continuity_and_cli(tmp_path):
    from packsphere.billing_receipts import digest

    def page(after, ids, cursor):
        obj = dict(
            schema="packsphere.billing.receipt-ledger.v1",
            tenant_id=1,
            after_id=after,
            through_id=2,
            count=len(ids),
            next_after_id=cursor,
            totals_by_currency={},
            items=[],
            verified_payment=False,
            non_fiscal=True,
        )
        for number in ids:
            evidence = dict(
                tenant_id=1,
                draft_id=1,
                actor_id=1,
                reference="x",
                amount_minor=100,
                currency="EUR",
                source="manual",
                review_sha256="0" * 64,
            )
            obj["items"].append(
                {
                    "id": number,
                    **evidence,
                    "sha256": digest(evidence),
                    "verified_payment": False,
                    "fiscal_receipt": False,
                }
            )
        if ids:
            obj["totals_by_currency"] = {"EUR": len(ids) * 100}
        obj["sha256"] = digest(obj)
        return obj

    a, b = page(0, [1], 1), page(1, [2], None)
    assert verify_pages([a, b])["count"] == 2
    with pytest.raises(ValueError):
        verify_pages([b, a])
    with pytest.raises(ValueError):
        verify_pages([a])
    files = []
    for i, doc in enumerate((a, b)):
        path = tmp_path / f"p{i}.json"
        path.write_text(json.dumps(doc))
        files.append(str(path))
    assert receipt_main(files) == 0
    (tmp_path / "link").symlink_to(files[0])
    assert receipt_main([str(tmp_path / "link")]) == 2
