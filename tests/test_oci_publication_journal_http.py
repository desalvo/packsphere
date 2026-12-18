"""End-to-end HTTP coverage of durable OCI blob publication intents."""

import hashlib
from sqlalchemy import select, create_engine
from sqlalchemy.orm import Session
from packsphere.db import PublicationIntent
from test_core import auth, client  # noqa: F401


def test_monolithic_blob_persists_committed_journal(client, tmp_path):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "journaloci"}).status_code == 201
    token = client.post(
        "/api/tenants/journaloci/credentials",
        headers=h,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    content = b"durable monolithic OCI"
    digest = hashlib.sha256(content).hexdigest()
    response = client.post(
        "/v2/journaloci/demo/blobs/uploads/?digest=sha256:" + digest,
        headers={"Authorization": "Bearer " + token},
        content=content,
    )
    assert response.status_code == 201, response.text
    db = Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}"))
    try:
        rows = list(db.scalars(select(PublicationIntent).where(PublicationIntent.digest == digest)))
        assert len(rows) == 1
        assert rows[0].size == len(content)
        assert rows[0].state == "committed"
        assert rows[0].operation_key.startswith("oci-monolithic:")
    finally:
        db.close()


def test_resumable_blob_persists_committed_journal(client, tmp_path):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "journalresume"}).status_code == 201
    token = client.post(
        "/api/tenants/journalresume/credentials",
        headers=h,
        json={"label": "publisher", "scope": "publish", "lifetime_minutes": 10},
    ).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    response = client.post("/v2/journalresume/demo/blobs/uploads/", headers=headers)
    assert response.status_code == 202
    location = response.headers["Location"]
    content = b"durable resumable OCI"
    assert client.patch(location, headers=headers, content=content).status_code == 202
    digest = hashlib.sha256(content).hexdigest()
    response = client.put(location + "?digest=sha256:" + digest, headers=headers)
    assert response.status_code == 201, response.text
    db = Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}"))
    try:
        rows = list(db.scalars(select(PublicationIntent).where(PublicationIntent.digest == digest)))
        assert len(rows) == 1
        assert rows[0].state == "committed"
        assert rows[0].operation_key.startswith("oci-resumable:")
    finally:
        db.close()
