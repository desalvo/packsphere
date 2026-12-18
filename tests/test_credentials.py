from test_core import auth, client  # noqa: F401


def test_ci_credentials_lifecycle(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "ci-test"}).status_code == 201
    issued = client.post(
        "/api/tenants/ci-test/credentials", headers=h, json={"label": "test", "scope": "upload", "lifetime_minutes": 15}
    )
    assert issued.status_code == 201, issued.text
    credential = issued.json()
    bearer = {"Authorization": "Bearer " + credential["token"]}
    assert (
        client.post(
            "/api/ci/ci-test/artifacts/hello.txt", headers=bearer, files={"file": ("hello.txt", b"hi")}
        ).status_code
        == 201
    )
    assert client.get("/files/ci-test/hello.txt").content == b"hi"
    assert (
        client.post(
            "/api/ci/ci-test/publish",
            headers=bearer,
            json={"kind": "apt", "project": "example", "distribution": "trixie", "artifact_names": ["hello.txt"]},
        ).status_code
        == 403
    )
    assert client.post("/api/tenants", headers=h, json={"slug": "different"}).status_code == 201
    assert (
        client.post("/api/ci/different/artifacts/fail", headers=bearer, files={"file": ("fail", b"no")}).status_code
        == 401
    )
    assert client.delete(f"/api/tenants/ci-test/credentials/{credential['id']}", headers=h).status_code == 200
    assert (
        client.post("/api/ci/ci-test/artifacts/second", headers=bearer, files={"file": ("second", b"no")}).status_code
        == 401
    )


def test_credential_validation(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "tokens"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/tokens/credentials", headers=h, json={"label": "bad", "lifetime_minutes": 0}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/tenants/tokens/credentials", headers=h, json={"label": "bad", "scope": "admin"}).status_code
        == 422
    )
