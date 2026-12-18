"""r252: OCI credential safety and billing receipt evidence integrity."""

import os
import copy
import pytest
from packsphere.oci_mirror_import import ImportErrorOCI, import_layout
from packsphere.billing_receipt_ledger import page, verify_page
from packsphere.billing_receipts import digest
from test_oci_mirror_import import fixture
from test_billing_receipts import db, draft
from packsphere.billing_review import transition
from packsphere.billing_receipts import record


def test_oci_import_rejects_token_hardlink(tmp_path):
    layout, _ = fixture(tmp_path)
    token = tmp_path / "secret"
    token.write_text("test-token")
    token.chmod(0o600)
    os.link(token, tmp_path / "other")
    with pytest.raises(ImportErrorOCI, match="Unsafe registry token"):
        import_layout(layout, "https://registry.test", "tenant", "project", token_file=token)


def test_oci_import_rejects_invalid_utf8_token(tmp_path):
    layout, _ = fixture(tmp_path)
    token = tmp_path / "secret"
    token.write_bytes(b"\xff\xfe")
    token.chmod(0o600)
    with pytest.raises(ImportErrorOCI, match="UTF-8"):
        import_layout(layout, "https://registry.test", "tenant", "project", token_file=token)


def test_oci_import_rejects_empty_token(tmp_path):
    layout, _ = fixture(tmp_path)
    token = tmp_path / "secret"
    token.touch(mode=0o600)
    with pytest.raises(ImportErrorOCI, match="Unsafe registry token"):
        import_layout(layout, "https://registry.test", "tenant", "project", token_file=token)


def test_ledger_rejects_boolean_tenant_even_with_recomputed_digest(db):
    did = draft(db)
    transition(db, 1, did, action="reviewed", actor_id=1, expected_sha256="0" * 64)
    record(db, 1, did, actor_id=1, reference="tenant-boolean", amount_minor=100)
    document = copy.deepcopy(page(db, 1))
    # An attacker could build a mathematically equal tenant ID (True == 1).
    # Reject it even if all digest fields are re-derived.
    item = document["items"][0]
    item["tenant_id"] = True
    item["sha256"] = digest(
        {
            k: item[k]
            for k in (
                "tenant_id",
                "draft_id",
                "actor_id",
                "reference",
                "amount_minor",
                "currency",
                "source",
                "review_sha256",
            )
        }
    )
    document["sha256"] = digest({k: v for k, v in document.items() if k != "sha256"})
    with pytest.raises(ValueError, match="Invalid receipt ledger entry"):
        verify_page(document)
