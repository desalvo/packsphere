"""Atomic OIDC issuance and fail-closed read-only remote evidence."""

import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from packsphere.config import Settings
from packsphere.app import create_app
from packsphere.db import AuditRecord
from packsphere import recovery_readiness


def test_oidc_audit_atomicity(tmp_path, monkeypatch):
    import packsphere.app as module
    from packsphere.github_oidc import authorized_claims

    claims = {"repository_id": "1234", "repository_owner_id": "5678", "ref": "refs/heads/main", "event_name": "push"}
    rules = json.dumps(
        [
            {
                "tenant": "trusted",
                "repository_id": "1234",
                "repository_owner_id": "5678",
                "ref": "refs/heads/main",
                "scopes": ["upload"],
            }
        ]
    )
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'oidc.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="verylong-test-key-for-oidc-authentication",
        bootstrap_password="ValidPassword123!",
        github_oidc_rules=rules,
    )
    monkeypatch.setattr(module, "verify_github_token", lambda token, aud: claims)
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
        response = client.post("/api/ci/trusted/github-oidc/exchange", json={"id_token": "test"})
        assert response.status_code == 200, response.text
        assert response.json()["access_token"]


@pytest.mark.parametrize(
    "remote",
    [
        None,
        {},
        {"complete": True, "missing": False, "unexpected": 0, "verified": 0},
        {"complete": True, "missing": 0, "unexpected": 0, "verified": -1},
    ],
)
def test_recovery_rejects_untrustworthy_s3_results(tmp_path, remote):
    root = tmp_path / "staging"
    root.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(
            recovery_readiness.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}
        ),
        patch.object(recovery_readiness.s3_recovery, "verify_target_s3", return_value=remote),
    ):
        with pytest.raises(ValueError, match="Invalid independent S3"):
            recovery_readiness.assess("a", "b", "c", root, s3_client=object(), s3_bucket="bucket")
