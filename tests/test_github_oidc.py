import json
from fastapi.testclient import TestClient
from packsphere.config import Settings
from packsphere.app import create_app
from packsphere.github_oidc import authorized_claims

CLAIMS = {"repository_id": "1234", "repository_owner_id": "5678", "ref": "refs/heads/main", "event_name": "push"}
RULES = json.dumps(
    [
        {
            "tenant": "trusted",
            "repository_id": "1234",
            "repository_owner_id": "5678",
            "ref": "refs/heads/main",
            "scopes": ["upload", "publish"],
        }
    ]
)


def test_oidc_rules_fail_closed():
    assert authorized_claims(CLAIMS, RULES, "trusted", "upload")
    for changed in (
        {"repository_id": "999"},
        {"ref": "refs/heads/evil"},
        {"repository_owner_id": "12"},
        {"event_name": "pull_request"},
    ):
        assert not authorized_claims({**CLAIMS, **changed}, RULES, "trusted", "publish")
    assert not authorized_claims(CLAIMS, RULES, "other", "upload")
    assert not authorized_claims(CLAIMS, "*", "trusted", "upload")
    assert not authorized_claims(CLAIMS, RULES, "trusted", "delete")


def test_exchange_enforces_identity_scope_and_tenant(tmp_path, monkeypatch):
    import packsphere.app as module

    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'oidc.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="verylong-test-key-for-oidc-authentication",
        bootstrap_password="ValidPassword123!",
        github_oidc_rules=RULES,
    )
    monkeypatch.setattr(
        module,
        "verify_github_token",
        lambda token, aud: CLAIMS if token == "validated" else (_ for _ in ()).throw(ValueError()),
    )
    with TestClient(create_app(settings)) as client:
        login = client.post("/api/login", json={"username": "admin", "password": "ValidPassword123!"}).json()[
            "access_token"
        ]
        assert (
            client.post(
                "/api/tenants", json={"slug": "trusted"}, headers={"Authorization": "Bearer " + login}
            ).status_code
            == 201
        )
        url = "/api/ci/trusted/github-oidc/exchange"
        assert client.post(url, json={"id_token": "invalid"}).status_code == 401
        assert client.post(url, json={"id_token": "validated", "scope": "admin"}).status_code == 422
        assert client.post("/api/ci/other/github-oidc/exchange", json={"id_token": "validated"}).status_code == 403
        response = client.post(url, json={"id_token": "validated", "scope": "upload"})
        assert response.status_code == 200, response.text
        assert response.json()["expires_in"] == 600
        bearer = {"Authorization": "Bearer " + response.json()["access_token"]}
        assert (
            client.post(
                "/api/ci/trusted/artifacts/oidc.txt", headers=bearer, files={"file": ("oidc.txt", b"data")}
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/ci/trusted/publish",
                headers=bearer,
                json={"kind": "apt", "project": "test", "distribution": "bookworm", "artifact_names": ["oidc.txt"]},
            ).status_code
            == 403
        )
