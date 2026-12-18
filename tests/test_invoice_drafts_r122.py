from datetime import datetime, timezone
from copy import deepcopy
import pytest
from test_core import client, auth  # noqa: F401
from packsphere.invoice_drafts import verify


def test_preview_end_to_end_tenant_isolated(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "invoicea"}).status_code == 201
    assert client.post("/api/tenants", headers=h, json={"slug": "invoiceb"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/invoicea/ledger",
            headers=h,
            json={"event_key": "invoice-event", "kind": "publish_jobs", "quantity": 2, "unit": "jobs"},
        ).status_code
        == 201
    )
    path = "/api/tenants/invoicea/billing/preview?start=2020-01-01T00:00:00%2B00:00&end=2100-01-01T00:00:00%2B00:00&plan=developer&tax_rate=22"
    response = client.get(path, headers=h)
    assert response.status_code == 200, response.text
    doc = response.json()
    assert doc["subtotal_eur"] == "0.20" and doc["tax_eur"] == "0.04"
    assert doc["total_eur"] == "0.24" and doc["billable"] is False
    assert verify(doc)
    assert client.get(path, headers=h).json() == doc
    changed = deepcopy(doc)
    changed["total_eur"] = "999.99"
    assert not verify(changed)
    assert client.get(path.replace("invoicea", "invoiceb"), headers=h).json()["subtotal_eur"] == "0.00"
    assert client.get(path).status_code == 401


@pytest.mark.parametrize(
    "period",
    [
        "start=2026-01-01T00:00:00&end=2026-02-01T00:00:00",
        "start=2026-02-01T00:00:00%2B00:00&end=2026-01-01T00:00:00%2B00:00",
    ],
)
def test_preview_rejects_bad_period(client, period):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "badperiod"}).status_code == 201
    assert client.get("/api/tenants/badperiod/billing/preview?" + period, headers=h).status_code == 422


def test_preview_rejects_invalid_tax_and_plan(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "badtax"}).status_code == 201
    base = "/api/tenants/badtax/billing/preview?start=2026-01-01T00:00:00%2B00:00&end=2026-02-01T00:00:00%2B00:00"
    for extra in ("&tax_rate=NaN", "&tax_rate=-1", "&tax_rate=101", "&plan=invalid"):
        assert client.get(base + extra, headers=h).status_code == 422
