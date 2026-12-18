from test_core import client, auth  # noqa: F401


def test_ledger_idempotence_and_tenant_scoping(client):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "ledgerdemo"}).status_code == 201
    url = "/api/tenants/ledgerdemo/ledger"
    data = {"event_key": "build-01", "kind": "upload_bytes", "quantity": 42, "unit": "bytes"}
    first = client.post(url, headers=headers, json=data)
    assert first.status_code == 201, first.text
    assert first.json()["idempotent"] is False
    second = client.post(url, headers=headers, json=data)
    assert second.status_code == 201 and second.json()["idempotent"] is True
    assert len(client.get(url, headers=headers).json()) == 1
    assert client.post(url, headers=headers, json={**data, "quantity": 43}).status_code == 409


def test_private_registry_challenge(client):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "challenge"}).status_code == 201
    cred = client.post(
        "/api/tenants/challenge/credentials",
        headers=headers,
        json={"label": "test", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    assert (
        client.put(
            "/api/oci/challenge/project/visibility",
            headers={"Authorization": "Bearer " + cred},
            json={"visibility": "private"},
        ).status_code
        == 200
    )
    response = client.get("/v2/challenge/project/tags/list")
    assert response.status_code == 401
    challenge = response.headers.get("www-authenticate", "")
    assert "Bearer realm=" in challenge and "repository:challenge/project:pull" in challenge
