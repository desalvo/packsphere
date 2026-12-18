"""Ledger, outbox and audit must share one durable transaction."""

from sqlalchemy import select
from test_core import client, auth
from packsphere.db import AuditRecord, LedgerEvent, OutboxEvent


def test_ledger_write_has_atomic_audit(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "ledger270"}).status_code == 201
    result = client.post(
        "/api/tenants/ledger270/ledger",
        headers=h,
        json={"event_key": "ledger270-event", "kind": "upload_bytes", "quantity": 100, "unit": "bytes"},
    )
    assert result.status_code == 201, result.text
    audit = client.get("/api/admin/audit", headers=h, params={"action": "tenant.ledger.record"})
    assert audit.status_code == 200, audit.text
    assert audit.json()["total"] == 1
    repeat = client.post(
        "/api/tenants/ledger270/ledger",
        headers=h,
        json={"event_key": "ledger270-event", "kind": "upload_bytes", "quantity": 100, "unit": "bytes"},
    )
    assert repeat.status_code == 201 and repeat.json()["idempotent"] is True
    assert client.get("/api/admin/audit", headers=h, params={"action": "tenant.ledger.record"}).json()["total"] == 1


def test_artifact_upload_is_atomically_audited(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "art270"}).status_code == 201
    result = client.post(
        "/api/tenants/art270/artifacts/example.txt", headers=h, files={"file": ("example.txt", b"hello-270")}
    )
    assert result.status_code == 201, result.text
    audit = client.get("/api/admin/audit", headers=h, params={"action": "tenant.artifact.upload"})
    assert audit.status_code == 200 and audit.json()["total"] == 1
    assert client.get("/files/art270/example.txt", headers=h).content == b"hello-270"
    repeat = client.post(
        "/api/tenants/art270/artifacts/example.txt", headers=h, files={"file": ("example.txt", b"hello-270")}
    )
    assert repeat.status_code == 409
    assert client.get("/api/admin/audit", headers=h, params={"action": "tenant.artifact.upload"}).json()["total"] == 1
