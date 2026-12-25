import hashlib
import hmac
import json
import secrets
import time
from unittest.mock import patch
from urllib.parse import parse_qs

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from ephemeral_credentials import TEST_PASSWORD, fresh_password
from test_core import auth
from test_quota_postgres import postgres as postgres
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.stripe_test import SWITCH, verify, configured

ROOT = "/api/admin/stripe/default"
HOOK = "/api/stripe/webhook"
FIRST = {"plan": "team", "request_id": "subscription_001"}


def test_default_free(client):
    headers = auth(client)
    with patch("packsphere.stripe_test.HTTPSConnection") as external:
        assert client.get(SWITCH, headers=headers).json() == dict(enabled=False, configured=False, mode="test")
        assert client.patch(SWITCH, headers=headers, json={"enabled": True}).status_code == 409
        assert client.post(ROOT + "/checkout", headers=headers, json=FIRST).status_code == 403
        assert client.post(HOOK, content=b"{}").status_code == 403
        external.assert_not_called()


def test_signature_clock_and_live_rejection():
    key = secrets.token_urlsafe(32)
    for offset, mode in ((-301, False), (360, False), (0, True)):
        stamp = str(int(time.time()) + offset)
        body = json.dumps({"livemode": mode, "id": "evt_a", "type": "test", "data": {"object": {}}}).encode()
        sig = hmac.digest(key.encode(), stamp.encode() + b"." + body, "sha256").hex()
        with pytest.raises(HTTPException):
            verify(body, f"t={stamp},v1={sig}", key)


def exercise(tmp_path, url):
    cfg = Settings(
        database_url=url,
        storage_root=str(tmp_path / "data"),
        jwt_secret=secrets.token_urlsafe(48),
        bootstrap_password=TEST_PASSWORD,
        public_base_url="https://packsphere.invalid",
        stripe_test_key="sk_test_" + secrets.token_hex(24),
        stripe_webhook_secret="whsec_" + secrets.token_hex(24),
        stripe_starter_price="price_" + secrets.token_hex(12),
        stripe_team_price="price_" + secrets.token_hex(12),
    )
    assert cfg.stripe_test_key not in repr(cfg) and cfg.stripe_webhook_secret not in repr(cfg)
    assert not configured(cfg.model_copy(update={"stripe_test_key": "sk_live_" + secrets.token_hex(24)}))
    with TestClient(create_app(cfg)) as client, patch("packsphere.stripe_test.HTTPSConnection") as connection:
        h = auth(client)
        login = {"username": "reader", "password": fresh_password()}
        assert client.post("/api/users", headers=h, json=login).status_code == 201
        read = {"Authorization": "Bearer " + client.post("/api/login", json=login).json()["access_token"]}
        for headers in [read, {}]:
            assert client.patch(SWITCH, headers=headers, json={"enabled": True}).status_code in (401, 403)
            assert client.post(ROOT + "/checkout", headers=headers, json=FIRST).status_code in (401, 403)
        assert not client.get(SWITCH, headers=h).json()["enabled"]
        assert client.post(ROOT + "/checkout", headers=h, json=FIRST).status_code == 403
        connection.assert_not_called()
        assert client.patch(SWITCH, headers=h, json={"enabled": True}).json()["enabled"]
        response = connection.return_value.getresponse.return_value
        response.status = 200
        ref = hashlib.sha256(b"1:subscription_001").hexdigest()
        checkout = dict(
            id="cs_test_" + secrets.token_hex(12),
            client_reference_id=ref,
            mode="subscription",
            status="open",
            livemode=False,
            url="https://checkout.stripe.com/c/test",
        )
        response.read.return_value = json.dumps(checkout).encode()
        for _ in range(2):
            assert client.post(ROOT + "/checkout", headers=h, json=FIRST).json() == dict(
                mode="test", url=checkout["url"]
            )
        calls = connection.return_value.request.call_args_list
        assert [c.args[0] for c in calls] == ["POST", "GET"]
        assert calls[0].args[1] == "/v1/checkout/sessions" and calls[0].args[3]["Idempotency-Key"] == ref
        assert parse_qs(calls[0].args[2])["line_items[0][price]"] == [cfg.stripe_team_price]
        assert client.post(ROOT + "/checkout", headers=h, json={**FIRST, "plan": "starter"}).status_code == 409
        sub = dict(
            id="sub_A",
            status="active",
            customer="cus_A",
            livemode=False,
            items={"data": [{"price": {"id": cfg.stripe_team_price}, "quantity": 1}]},
        )

        def provider(live=False):
            response.read.return_value = json.dumps(
                {**checkout, "status": "complete", "customer": "cus_A", "subscription": sub, "livemode": live}
            ).encode()

        provider()

        def send(ident, kind, oid, corrupt=False):
            body = json.dumps({"livemode": False, "id": ident, "type": kind, "data": {"object": {"id": oid}}}).encode()
            stamp = str(int(time.time()))
            signature = hmac.digest(cfg.stripe_webhook_secret.encode(), stamp.encode() + b"." + body, "sha256").hex()
            return client.post(
                HOOK,
                content=body + (b" " if corrupt else b""),
                headers={"Stripe-Signature": f"t={stamp},v1=invalid,v1={signature}"},
            )

        first = ("evt_A", "checkout.session.completed", checkout["id"])
        assert send(*first, corrupt=True).status_code == 401
        assert send(*first).json()["state"] == "active"
        assert send(*first).json() == {"duplicate": True}
        assert send("evt_A", "checkout.session.expired", checkout["id"]).status_code == 409
        sub["status"] = "past_due"
        provider()
        assert send("evt_B", "customer.subscription.updated", sub["id"]).json()["state"] == "past_due"
        provider(True)
        assert client.post(ROOT + "/reconcile", headers=h).status_code == 502
        sub["status"] = "canceled"
        provider()
        assert client.post(ROOT + "/reconcile", headers=h).json()["state"] == "canceled"
        assert not client.patch(SWITCH, headers=h, json={"enabled": False}).json()["enabled"]
        connection.reset_mock()
        assert client.post(ROOT + "/reconcile", headers=h).status_code == 403
        assert send(*first).status_code == 403
        connection.assert_not_called()


def test_test_checkout(tmp_path):
    exercise(tmp_path, f"sqlite:///{tmp_path / 'billing.db'}")


def test_postgres_checkout(tmp_path, postgres):
    exercise(tmp_path, postgres.url.render_as_string(hide_password=False))


def test_disabled_across_restart_and_retry_without_provider(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'restart.db'}",
        storage_root=str(tmp_path / "data"),
        jwt_secret=secrets.token_urlsafe(48),
        bootstrap_password=TEST_PASSWORD,
        public_base_url="https://packsphere.invalid",
    )
    configured_settings = settings.model_copy(
        update=dict(
            stripe_test_key="sk_test_" + secrets.token_hex(24),
            stripe_webhook_secret="whsec_" + secrets.token_hex(24),
            stripe_starter_price="price_" + secrets.token_hex(12),
            stripe_team_price="price_" + secrets.token_hex(12),
        )
    )
    with patch("packsphere.stripe_test.HTTPSConnection") as connector:
        for cfg in [settings, configured_settings]:
            with TestClient(create_app(cfg)) as client:
                headers = auth(client)
                assert client.get(SWITCH, headers=headers).json() == {
                    "enabled": False,
                    "configured": cfg is configured_settings,
                    "mode": "test",
                }
                assert client.post(ROOT + "/checkout", headers=headers, json=FIRST).status_code == 403
                connector.assert_not_called()
                if cfg is configured_settings:
                    assert client.patch(SWITCH, headers=headers, json={"enabled": True}).json()["enabled"]
        # Simulate loss of a response after the provider may already have accepted the request.
        connector.return_value.getresponse.side_effect = TimeoutError()
        for _ in range(2):
            with TestClient(create_app(configured_settings)) as client:
                headers = auth(client)
                assert client.get(SWITCH, headers=headers).json()["enabled"]
                assert client.post(ROOT + "/checkout", headers=headers, json=FIRST).status_code == 502
        attempts = connector.return_value.request.call_args_list
        assert len(attempts) == 2
        assert attempts[0].args[3]["Idempotency-Key"] == attempts[1].args[3]["Idempotency-Key"]
        assert attempts[0].args[2] == attempts[1].args[2]
        with TestClient(create_app(configured_settings)) as client:
            assert not client.patch(SWITCH, headers=auth(client), json={"enabled": False}).json()["enabled"]
        connector.reset_mock()
        with TestClient(create_app(configured_settings)) as client:
            headers = auth(client)
            assert not client.get(SWITCH, headers=headers).json()["enabled"]
            assert client.post(ROOT + "/checkout", headers=headers, json=FIRST).status_code == 403
            assert client.post(ROOT + "/reconcile", headers=headers).status_code == 403
            assert client.post(HOOK, content=b"{}").status_code == 403
            connector.assert_not_called()
