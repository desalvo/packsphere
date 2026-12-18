"""Reject ambiguous and impossible metadata in portable administrative archives."""

import json
import pytest
from test_billing_receipts import db
from packsphere import audit_bundle, receipt_bundle


def _audit_page(*args, **kwargs):
    return {
        "schema": "packsphere.audit.evidence.page.v2",
        "tenant_id": None,
        "after_id": 0,
        "through_id": 0,
        "next_cursor": 0,
        "has_more": False,
        "count": 0,
        "records": [],
        "records_sha256": audit_bundle.audit_evidence._digest([]),
    }


def test_audit_archive_rejects_boolean_tenant_and_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(audit_bundle.audit_evidence, "snapshot_page", _audit_page)
    folder = tmp_path / "audit"
    audit_bundle.export(None, folder)
    path = folder / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["tenant_id"] = True
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="totals"):
        audit_bundle.verify(folder)
    manifest["tenant_id"] = None
    manifest["pages"][0]["count"] = True
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="page count"):
        audit_bundle.verify(folder)


def test_archive_json_rejects_nonfinite_and_duplicate_fields():
    for raw in (b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1,"x":2}'):
        with pytest.raises(ValueError):
            audit_bundle._decode(raw)


def test_receipt_archive_rejects_boolean_descriptor(db, tmp_path):
    folder = tmp_path / "receipts"
    receipt_bundle.export(db, folder, tenant_id=1)
    manifest_file = folder / "manifest.json"
    manifest = json.loads(manifest_file.read_text())
    manifest["pages"][0]["count"] = True
    manifest_file.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="page count"):
        receipt_bundle.verify(folder)
