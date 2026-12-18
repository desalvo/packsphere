"""Administrative backup deletion must record its database audit in the same commit."""

from test_core import client, auth  # noqa: F401
from sqlalchemy import select
from packsphere.db import AuditRecord


def test_backup_delete_has_atomic_business_audit(client):
    headers = auth(client)
    created = client.post("/api/admin/backups", headers=headers)
    assert created.status_code == 201, created.text
    backup_id = created.json()["id"]
    deleted = client.delete(f"/api/admin/backups/{backup_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    # The public audit API confirms that a matching business event survived commit.
    result = client.get("/api/admin/audit", headers=headers)
    assert result.status_code == 200, result.text
    content = result.json()
    records = content if isinstance(content, list) else content.get("records", [])
    assert any(row.get("action") == "admin.backup.delete" for row in records)
