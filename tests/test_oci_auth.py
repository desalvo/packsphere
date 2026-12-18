import base64
from test_core import client, auth  # noqa: F401


def test_oci_scoped_token_and_private_access(client):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "registry"}).status_code == 201
    credential = client.post(
        "/api/tenants/registry/credentials",
        headers=admin,
        json={"label": "setup", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    assert (
        client.put(
            "/api/oci/registry/demo/visibility",
            headers={"Authorization": "Bearer " + credential},
            json={"visibility": "private"},
        ).status_code
        == 200
    )
    credentials = "Basic " + base64.b64encode(b"admin:StrongPassword123!").decode()
    # The fixture may define different admin credentials; use its known default.
    response = client.get(
        "/auth/token",
        params={"service": "packsphere", "scope": "repository:registry/demo:pull"},
        headers={"Authorization": credentials},
    )
    assert response.status_code == 200
    jwt = response.json()["token"]
    token_headers = {"Authorization": "Bearer " + jwt}
    assert client.get("/v2/registry/demo/tags/list", headers=token_headers).status_code == 200
    assert (
        client.put(
            "/api/oci/registry/other/visibility",
            headers={"Authorization": "Bearer " + credential},
            json={"visibility": "private"},
        ).status_code
        == 200
    )
    assert client.get("/v2/registry/other/tags/list", headers=token_headers).status_code == 403
    assert client.post("/v2/registry/demo/blobs/uploads/", headers=token_headers).status_code == 403
    assert client.get("/auth/token", params={"scope": "repository:registry/demo:pull"}).status_code == 401
    assert (
        client.get(
            "/auth/token", params={"scope": "repository:registry/demo:garbage"}, headers={"Authorization": credentials}
        ).status_code
        == 400
    )
