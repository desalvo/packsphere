from test_core import client, auth  # noqa: F401


def test_billing_estimates_are_tenant_isolated_and_idempotent(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "billingone"}).status_code == 201
    assert client.post("/api/tenants", headers=h, json={"slug": "billingtwo"}).status_code == 201
    datum = {"event_key": "billing-metric-1", "kind": "download_bytes", "quantity": 2000000, "unit": "bytes"}
    assert client.post("/api/tenants/billingone/ledger", headers=h, json=datum).status_code == 201
    first = client.get("/api/tenants/billingone/billing/estimate?plan=developer", headers=h)
    assert first.status_code == 200
    assert first.json()["total_eur"] == "0.10"
    assert first.json()["billable"] is False
    assert client.post("/api/tenants/billingone/ledger", headers=h, json=datum).json()["idempotent"] is True
    assert client.get("/api/tenants/billingone/billing/estimate?plan=developer", headers=h).json() == first.json()
    assert (
        client.get("/api/tenants/billingtwo/billing/estimate?plan=developer", headers=h).json()["total_eur"] == "0.00"
    )
    assert client.get("/api/tenants/billingone/billing/estimate?plan=unknown", headers=h).status_code == 422
    assert client.get("/api/tenants/billingone/billing/estimate").status_code == 401
