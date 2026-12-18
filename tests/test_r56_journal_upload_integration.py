"""Exercise committed publication intents through actual HTTP upload paths."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import PublicationIntent, Tenant, Artifact
from test_core import client, auth  # noqa: F401


def test_user_upload_commits_journal_before_completion(client, tmp_path):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "journaltest"}).status_code == 201
    response = client.post(
        "/api/tenants/journaltest/artifacts/first", headers=headers, files={"file": ("x", b"journal content")}
    )
    assert response.status_code == 201, response.text
    # The API must not merely import the journal: it must call begin and
    # transition for a successfully published artifact.
    assert response.json()["sha256"]
    with Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}")) as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "journaltest"))
        records = list(db.scalars(select(PublicationIntent).where(PublicationIntent.tenant_id == tenant.id)))
        assert len(records) == 1
        assert records[0].state == "committed"
        assert records[0].digest == response.json()["sha256"]
        assert records[0].size == len(b"journal content")


def test_ci_upload_with_journal_does_not_regress(client, tmp_path):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "journalsvc"}).status_code == 201
    token = client.post(
        "/api/tenants/journalsvc/credentials",
        headers=headers,
        json={"label": "uploader", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    r = client.post(
        "/api/ci/journalsvc/artifacts/ci-test",
        headers={"Authorization": "Bearer " + token},
        files={"file": ("x", b"ci data")},
    )
    assert r.status_code == 201, r.text
    with Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}")) as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "journalsvc"))
        records = list(db.scalars(select(PublicationIntent).where(PublicationIntent.tenant_id == tenant.id)))
        assert len(records) == 1 and records[0].state == "committed"
