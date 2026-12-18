from test_core import auth, client


def test_dashboard_routes(client):
    r = client.get("/")
    assert r.status_code == 200 and "PackSphere" in r.text
    assert client.get("/static/site.js").status_code == 200
    assert client.get("/api/me").status_code == 401
    h = auth(client)
    assert client.get("/api/me", headers=h).json()["is_admin"] is True
    assert len(client.get("/api/users", headers=h).json()) == 1
    assert client.get("/api/tenants/default/members", headers=h).json()[0]["role"] == "owner"
    assert client.get("/api/tenants/default/events", headers=h).json() == []


def test_events_tenant_isolation(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "publish"}).status_code == 201
    assert (
        client.post("/api/tenants/publish/artifacts/readme.txt", headers=h, files={"file": ("a", b"hello")}).status_code
        == 201
    )
    e = client.get("/api/tenants/publish/events", headers=h).json()
    assert len(e) == 1 and e[0]["bytes"] == 5
    assert client.get("/api/tenants/publish/events?limit=300", headers=h).status_code == 422
    assert client.get("/api/tenants/default/events", headers=h).json() == []


def test_generations_missing_and_input(client):
    h = auth(client)
    base = "/api/tenants/default/repositories/project/apt/stable/bookworm/generations"
    assert client.get(base, headers=h).json() == {"current": None, "generations": []}
    assert client.get(base.replace("/apt/", "/evil/"), headers=h).status_code == 422
    assert client.get(base).status_code == 401
