import pytest
from fastapi.testclient import TestClient
from ephemeral_credentials import TEST_JWT_SECRET, TEST_PASSWORD, fresh_password
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.security import encode_token, decode_token

SECRET = TEST_JWT_SECRET


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret=SECRET,
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
        max_upload_bytes=10000,
    )
    with TestClient(create_app(settings)) as c:
        yield c


def auth(client):
    r = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_metadata_and_login(client):
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/api/info").json()["revision"] == __import__("packsphere").REVISION
    assert client.post("/api/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    assert client.get("/api/tenants").status_code == 401


def test_upload_permissions_and_accounting(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "example"}).status_code == 201
    result = client.post(
        "/api/tenants/example/artifacts/demo.txt?visibility=public",
        headers=h,
        files={"file": ("demo.txt", b"example payload")},
    )
    assert result.status_code == 201, result.text
    assert client.get("/files/example/demo.txt").content == b"example payload"
    assert client.get("/api/tenants/example/usage", headers=h).json()["storage_bytes"] == 15
    assert (
        client.post(
            "/api/tenants/example/artifacts/demo.txt", headers=h, files={"file": ("demo.txt", b"x")}
        ).status_code
        == 409
    )
    assert (
        client.post("/api/tenants/example/artifacts/huge", headers=h, files={"file": ("x", b"x" * 10001)}).status_code
        == 413
    )


def test_private_and_tenant_isolation(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "other"}).status_code == 201
    assert (
        client.post("/api/tenants/other/artifacts/secret", headers=h, files={"file": ("s", b"private")}).status_code
        == 201
    )
    assert client.get("/files/other/secret").status_code == 401
    assert client.get("/files/other/secret", headers=h).content == b"private"
    assert (
        client.post("/api/users", headers=h, json={"username": "reader", "password": TEST_PASSWORD}).status_code == 201
    )
    r = client.post("/api/login", json={"username": "reader", "password": TEST_PASSWORD})
    rh = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert client.get("/api/tenants/other/artifacts", headers=rh).status_code == 403
    assert (
        client.post("/api/tenants/other/members", headers=h, json={"username": "reader", "role": "reader"}).status_code
        == 201
    )
    assert client.get("/api/tenants/other/artifacts", headers=rh).status_code == 200
    assert client.post("/api/tenants/other/artifacts/deny", headers=rh, files={"file": ("x", b"x")}).status_code == 403


def test_token():
    token = encode_token(SECRET, 123, 60)
    assert decode_token(SECRET, token)["sub"] == "123"
    with pytest.raises(Exception):
        decode_token(SECRET[::-1], token)


def test_password_rotation(client):
    replacement = fresh_password()
    h = auth(client)
    assert (
        client.post(
            "/api/me/password", headers=h, json={"current_password": "wrong", "new_password": replacement}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/me/password",
            headers=h,
            json={"current_password": TEST_PASSWORD, "new_password": replacement},
        ).status_code
        == 200
    )
    assert client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).status_code == 401
    assert client.post("/api/login", json={"username": "admin", "password": replacement}).status_code == 200
