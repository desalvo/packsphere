from concurrent.futures import ThreadPoolExecutor
import secrets
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select, func
from ephemeral_credentials import TEST_PASSWORD, fresh_password
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import AuditRecord, LedgerEvent, OutboxEvent, SandboxEvent, make_engine, session_factory
from packsphere.sandbox_provider import issue
from test_core import auth
from test_quota_postgres import postgres as postgres

ROOT = "/api/admin/sandbox/default"
START = ROOT + "/subscriptions"
HOOK = "/api/sandbox/webhook"
FIRST = {"request_id": "starter_001", "plan": "starter"}


def test_isolated_admin_commands_and_reconciliation(client, tmp_path):
    h = auth(client)
    assert client.get(ROOT).status_code == 401
    assert client.post(HOOK, content=b"{}").status_code == 404
    user = {"username": "viewer", "password": fresh_password()}
    assert client.post("/api/users", headers=h, json=user).status_code == 201
    viewer = {"Authorization": "Bearer " + client.post("/api/login", json=user).json()["access_token"]}
    assert client.get(ROOT, headers=viewer).status_code == 403
    assert client.post(START, headers=viewer, json=FIRST).status_code == 403
    assert client.post(START, headers=h, json={**FIRST, "payment_method": "synthetic"}).status_code == 422
    assert client.post(START, headers=h, json={**FIRST, "plan": "live"}).status_code == 422
    result = client.post(START, headers=h, json=FIRST).json()
    assert result["mode"] == "sandbox" and not result["duplicate"] and not result["verified_payment"]
    sid = result["id"]
    assert client.post(START, headers=h, json=FIRST).json() == {**result, "duplicate": True}
    assert client.post(START, headers=h, json={**FIRST, "plan": "team"}).status_code == 409
    assert client.post("/api/tenants", headers=h, json={"slug": "other"}).status_code == 201
    assert not client.get(ROOT.replace("default", "other"), headers=h).json()["events"]
    url = f"{START}/{sid}"
    assert client.get(url.replace("default", "other") + "/invoice", headers=h).status_code == 404

    def simulate(action, i):
        return client.post(url + "/simulate", headers=h, json={"action": action, "request_id": f"teststep_{i}"})

    for i, action in enumerate(("fail", "renew", "invoice_reject", "invoice_accept", "cancel", "refund")):
        r = simulate(action, i)
        assert r.status_code == 200, r.text
        assert simulate(action, i).json()["duplicate"]
        if action == "invoice_accept":
            assert simulate("invoice_reject", 25).status_code == 409
    for action in ("renew", "refund", "cancel"):
        assert simulate(action, 30).status_code == 409
    result = client.get(ROOT, headers=h).json()
    (sub,) = result["subscriptions"]
    assert sub["status"] == "refunded" and sub["cycles"] == 2 and sub["paid_cents"] == 1000
    assert result["reconciled"] and len(result["events"]) == 7
    invoice = client.get(url + "/invoice", headers=h).json()
    assert invoice["refunded"] and invoice["invoice_status"] == "accepted"
    assert not invoice["fiscal"] and invoice["document_type"] == "NON_FISCAL"
    dbf = session_factory(make_engine(Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}")))
    with dbf.begin() as db:
        assert db.scalar(select(func.count()).select_from(AuditRecord).where(AuditRecord.action.like("sandbox.%"))) == 7
        for model in (LedgerEvent, OutboxEvent):
            assert db.scalar(select(func.count()).select_from(model)) == 0
        db.scalar(select(SandboxEvent)).paid_cents += 1
    assert not client.get(ROOT, headers=h).json()["reconciled"]
    assert client.get(url + "/invoice", headers=h).status_code == 409


def test_signed_webhook_sequence_and_race(tmp_path):
    check_deliveries(tmp_path, f"sqlite:///{tmp_path / 'callback.db'}")


def test_postgres_signed_webhook_sequence_and_race(tmp_path, postgres):
    check_deliveries(tmp_path, postgres.url.render_as_string(hide_password=False))


def check_deliveries(tmp_path, url):
    key = secrets.token_urlsafe(48)
    cfg = Settings(
        database_url=url,
        storage_root=str(tmp_path / "store"),
        sandbox_webhook_secret=key,
        jwt_secret=secrets.token_urlsafe(48),
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(cfg)) as c:
        h = auth(c)

        def deliver(signature=None, **change):
            data = dict(
                kind="subscription.started",
                tenant_id="default",
                subscription_id="b" * 32,
                reference="webhook_001",
                plan="team",
                amount_minor=4900,
            )
            body, sig = issue(key, **{**data, **change})
            return c.post(HOOK, content=body, headers={"X-PackSphere-Signature": signature or sig})

        assert deliver(signature="bad").status_code == 401
        assert deliver(now=1).status_code == 401
        assert c.post(HOOK, content=b"x" * 2049).status_code == 413
        assert deliver(sequence=2).status_code == 409
        assert deliver(currency="USD").status_code == 409
        assert deliver(amount_minor=1000).status_code == 409
        with ThreadPoolExecutor(3) as pool:
            responses = list(pool.map(lambda _: deliver().json()["duplicate"], range(3)))
        assert sorted(responses) == [False, True, True]
        assert deliver(plan="starter", amount_minor=1000).status_code == 409
        assert deliver(kind="subscription.renewed", sequence=3, reference="webhook_003").status_code == 409
        assert deliver(kind="subscription.renewed", sequence=2, reference="webhook_002").status_code == 200
        assert deliver().json()["duplicate"]
        report = c.get(ROOT, headers=h).json()
        assert report["reconciled"] and report["subscriptions"][0]["paid_cents"] == 9800
        assert len(report["events"]) == 2


def test_audit_failure_rolls_back_sandbox(client):
    h = auth(client)
    with patch("packsphere.commercial_sandbox.append_in_business_transaction", side_effect=RuntimeError("audit")):
        with pytest.raises(RuntimeError, match="audit"):
            client.post(START, headers=h, json=FIRST)
    assert client.get(ROOT, headers=h).json()["subscriptions"] == []
