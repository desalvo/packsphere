import base64
import xml.etree.ElementTree as ET
from test_core import client, auth


def issue(client, headers, tenants=None, projects=None):
    response = client.post(
        "/api/me/dav-tokens",
        headers=headers,
        json={"label": "test mount", "tenants": tenants or [], "projects": projects or [], "lifetime_minutes": 10},
    )
    assert response.status_code == 201, response.text
    return response.json()


def basic(user, token):
    secret = base64.b64encode(f"{user}:{token}".encode()).decode()
    return {"Authorization": "Basic " + secret}


def test_webdav_mount_read_only_and_revoke(client):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "music"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/music/artifacts/track.wav", headers=admin, files={"file": ("track.wav", b"music data")}
        ).status_code
        == 201
    )
    token = issue(client, admin, ["music"])
    h = basic("admin", token["token"])
    assert client.request("PROPFIND", "/dav", headers=h).status_code == 207
    res = client.request("PROPFIND", "/dav/music/files", headers=h)
    assert res.status_code == 207, res.text
    assert any(x.text and x.text.endswith("/track.wav") for x in ET.fromstring(res.content).iter("{DAV:}href"))
    assert client.get("/dav/music/files/track.wav", headers=h).content == b"music data"
    assert client.head("/dav/music/files/track.wav", headers=h).status_code == 200
    for method in ("PUT", "DELETE", "MKCOL", "MOVE", "COPY", "PROPPATCH"):
        assert client.request(method, "/dav/music/files/track.wav", headers=h).status_code == 405
    assert client.get("/dav/music/files/track.wav").status_code == 401
    assert client.delete(f"/api/me/dav-tokens/{token['id']}", headers=admin).status_code == 200
    assert client.get("/dav/music/files/track.wav", headers=h).status_code == 401


def test_webdav_tenant_isolation_and_projects(client):
    admin = auth(client)
    for slug in ("alpha", "beta"):
        assert client.post("/api/tenants", headers=admin, json={"slug": slug}).status_code == 201
    assert (
        client.post("/api/users", headers=admin, json={"username": "bob", "password": "CorrectHorse123!"}).status_code
        == 201
    )
    r = client.post("/api/login", json={"username": "bob", "password": "CorrectHorse123!"})
    bob = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert (
        client.post("/api/tenants/alpha/members", headers=admin, json={"username": "bob", "role": "reader"}).status_code
        == 201
    )
    assert client.post("/api/me/dav-tokens", headers=bob, json={"tenants": ["beta"]}).status_code == 403
    token = issue(client, bob)
    h = basic("bob", token["token"])
    assert client.request("PROPFIND", "/dav", headers=h).status_code == 207
    assert b"alpha" in client.request("PROPFIND", "/dav", headers=h).content
    assert b"beta" not in client.request("PROPFIND", "/dav", headers=h).content
    assert client.request("PROPFIND", "/dav/beta", headers=h).status_code == 404
    assert client.get("/dav/alpha/files/nope", headers=h).status_code == 404
    assert client.request("PROPFIND", "/dav", headers={**h, "Depth": "infinity"}).status_code == 400


def test_webdav_admin_filter(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "one"}).status_code == 201
    assert client.post("/api/tenants", headers=h, json={"slug": "two"}).status_code == 201
    token = issue(client, h, tenants=["one"], projects=["projecta"])
    body = client.request("PROPFIND", "/dav", headers=basic("admin", token["token"])).content
    assert b"one" in body and b"two" not in body
    assert (
        client.request("PROPFIND", "/dav/one/repositories", headers=basic("admin", token["token"])).status_code == 207
    )
