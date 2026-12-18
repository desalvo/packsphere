import json
from types import SimpleNamespace
import pytest
from packsphere import audit_bundle


def test_bundle_roundtrip_and_tamper(tmp_path, monkeypatch):
    rows = [{"id": i, "tenant_id": 1} for i in range(1, 6)]

    def fake(db, *, tenant_id=None, after_id=0, through_id=None, limit=1000, key=None):
        ceiling = 5 if through_id is None else through_id
        selected = [r for r in rows if after_id < r["id"] <= ceiling]
        page_rows = selected[:limit]
        entries = []
        for r in page_rows:
            entries.append(
                dict(
                    id=r["id"],
                    tenant_id=1,
                    occurred_at="2026-01-01",
                    request_id="r",
                    actor_id=None,
                    action="a",
                    resource="x",
                    method="GET",
                    status_code=200,
                    outcome="success",
                    ip_address=None,
                )
            )
        value = {
            "schema": "packsphere.audit.evidence.page.v2",
            "tenant_id": 1,
            "after_id": after_id,
            "through_id": ceiling,
            "next_cursor": page_rows[-1]["id"] if page_rows else after_id,
            "has_more": len(selected) > limit,
            "count": len(entries),
            "records": entries,
            "records_sha256": audit_bundle.audit_evidence._digest(entries),
        }
        if key:
            import hmac, hashlib

            value["hmac_sha256"] = hmac.new(key, audit_bundle._encode(value), hashlib.sha256).hexdigest()
        return value

    monkeypatch.setattr(audit_bundle.audit_evidence, "snapshot_page", fake)
    folder = tmp_path / "bundle"
    key = b"k" * 32
    assert audit_bundle.export(None, folder, tenant_id=1, page_size=2, key=key)["pages"] == 3
    assert audit_bundle.verify(folder, key=key, require_authentication=True)["count"] == 5
    with pytest.raises(ValueError):
        audit_bundle.verify(folder, key=b"z" * 32)
    page = folder / "page-00000001.json"
    page.write_bytes(page.read_bytes() + b" ")
    with pytest.raises(ValueError):
        audit_bundle.verify(folder, key=key)


def test_bundle_unexpected_files_and_symlinks(tmp_path, monkeypatch):
    def fake(*args, **kwargs):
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

    monkeypatch.setattr(audit_bundle.audit_evidence, "snapshot_page", fake)
    folder = tmp_path / "bundle"
    audit_bundle.export(None, folder)
    assert audit_bundle.verify(folder)["verified"]
    (folder / "junk").write_text("x")
    with pytest.raises(ValueError, match="Unexpected"):
        audit_bundle.verify(folder)
    (folder / "junk").unlink()
    page = folder / "page-00000000.json"
    page.rename(folder / "original")
    page.symlink_to(folder / "original")
    with pytest.raises((OSError, ValueError)):
        audit_bundle.verify(folder)
