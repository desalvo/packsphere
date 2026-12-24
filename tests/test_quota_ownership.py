"""Cross-protocol quota attribution and POSIX failure recovery via the real HTTP app."""

import hashlib

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from ephemeral_credentials import TEST_PASSWORD
from packsphere import oci_publication
from packsphere.db import Artifact, LedgerEvent, OCIUploadOwner, OutboxEvent, PublicationIntent
from packsphere.oci_metering_reconcile import reconcile
from packsphere.publication_journal import recover_verified_oci
from packsphere.reservations import user_storage_bytes
from test_core import auth


def credential(client, admin, slug="default"):
    issued = client.post(
        f"/api/tenants/{slug}/credentials",
        headers=admin,
        json={"label": "uploader", "scope": "publish", "lifetime_minutes": 15},
    )
    assert issued.status_code == 201
    return {"Authorization": "Bearer " + issued.json()["token"]}


def quota(client, admin, size):
    assert client.patch("/api/admin/users/1/quota", headers=admin, json={"quota_bytes": size}).status_code == 200


def blob(client, headers, body):
    digest = "sha256:" + hashlib.sha256(body).hexdigest()
    return client.post("/v2/default/tools/blobs/uploads/?digest=" + digest, headers=headers, content=body)


def test_quota_shared_across_principals_protocols_and_tenants(client, tmp_path):
    admin = auth(client)
    quota(client, admin, 9)
    assert client.post("/api/tenants", headers=admin, json={"slug": "other"}).status_code == 201
    service = credential(client, admin)
    assert (
        client.post("/api/ci/default/artifacts/a", headers=service, files={"file": ("a", b"1234")}).status_code == 201
    )
    assert blob(client, service, b"abc").status_code == 201
    assert blob(client, service, b"abc").status_code == 201
    assert (
        client.post("/api/tenants/other/artifacts/b", headers=admin, files={"file": ("b", b"xyz")}).status_code == 413
    )
    assert client.post("/api/tenants/other/artifacts/c", headers=admin, files={"file": ("c", b"xy")}).status_code == 201
    assert client.post("/api/ci/default/artifacts/d", headers=service, files={"file": ("d", b"z")}).status_code == 413
    token = client.get("/auth/token", params={"scope": "repository:default/tools:push"}, auth=("admin", TEST_PASSWORD))
    jwt = {"Authorization": "Bearer " + token.json()["token"]}
    assert blob(client, jwt, b"d").status_code == 413
    started = client.post("/v2/default/tools/blobs/uploads/", headers=jwt)
    location = started.headers["location"]
    assert client.patch(location, headers=jwt, content=b"e").status_code == 202
    finish = location + "?digest=sha256:" + hashlib.sha256(b"e").hexdigest()
    assert client.put(finish, headers=jwt).status_code == 413
    quota(client, admin, 10)
    assert client.put(finish, headers=jwt).status_code == 201
    assert (
        client.post("/api/tenants/other/reservations", headers=admin, json={"key": "too-much", "bytes": 1}).status_code
        == 409
    )
    stats = client.get("/api/tenants/default/usage", headers=admin).json()
    assert stats["storage_breakdown"] == {"artifact_bytes": 4, "oci_blob_bytes": 4}
    history = client.get("/api/tenants/default/events", headers=admin).json()
    assert sorted(row["bytes"] for row in history) == [1, 3, 4]
    assert len({row["id"] for row in history}) == 3
    assert stats["upload_bytes"] == stats["storage_bytes"] == stats["ledger_totals"]["upload_bytes"] == 8
    with Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}")) as db:
        assert set(db.scalars(select(Artifact.uploader_id))) == {1}
        assert user_storage_bytes(db, 1, tmp_path / "storage") == 10


@pytest.mark.parametrize("repair", ["journal", "metering"])
def test_crash_after_rename_rolls_back_meter_and_recovers_once(client, tmp_path, monkeypatch, repair):
    admin = auth(client)
    service = credential(client, admin)
    quota(client, admin, 4)

    def interrupted(*args, **kwargs):
        raise RuntimeError("injected post-rename failure")

    with monkeypatch.context() as patch:
        patch.setattr(oci_publication.audit, "append_in_business_transaction", interrupted)
        with pytest.raises(RuntimeError, match="injected"):
            blob(client, service, b"data")
    root = tmp_path / "storage"
    with Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}")) as db:
        assert db.scalar(select(PublicationIntent.state)) == "prepared"
        assert db.scalar(select(OCIUploadOwner.user_id)) == 1
        assert db.scalar(select(func.count()).select_from(LedgerEvent)) == 0
        assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 0
        assert user_storage_bytes(db, 1, root) == 4
        assert (
            client.post("/api/ci/default/artifacts/d", headers=service, files={"file": ("d", b"z")}).status_code == 413
        )
        if repair == "journal":
            assert recover_verified_oci(db, root, older_than_seconds=0, dry_run=False)["committed"] == 1
        else:
            assert reconcile(db, root, age_seconds=0, apply=True)["posted"] == 1
        db.commit()
        assert reconcile(db, root, age_seconds=0, apply=True)["posted"] == 0
        assert db.scalar(select(PublicationIntent.state).where(PublicationIntent.repository == "tools")) == "committed"
        assert db.scalar(select(func.sum(LedgerEvent.quantity))) == 4
        assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 1
    assert blob(client, service, b"data").status_code == 201
    assert client.get("/api/tenants/default/usage", headers=admin).json()["upload_bytes"] == 4


def test_tenant_reservations_cannot_ignore_existing_oci_or_be_ignored_by_ci(client):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "capped", "quota_bytes": 7}).status_code == 201
    service = credential(client, admin, "capped")
    digest = "sha256:" + hashlib.sha256(b"abc").hexdigest()
    assert (
        client.post("/v2/capped/tools/blobs/uploads/?digest=" + digest, headers=service, content=b"abc").status_code
        == 201
    )
    url = "/api/tenants/capped/reservations"
    assert client.post(url, headers=admin, json={"key": "large", "bytes": 5}).status_code == 409
    assert client.post(url, headers=admin, json={"key": "hold", "bytes": 3}).status_code == 201
    assert client.post("/api/ci/capped/artifacts/a", headers=service, files={"file": ("a", b"xy")}).status_code == 413
    assert client.post("/api/ci/capped/artifacts/b", headers=service, files={"file": ("b", b"x")}).status_code == 201


def test_hybrid_recovery_only_uses_the_local_oci_root(tmp_path, monkeypatch):
    from packsphere.db import Base, User, Tenant
    from packsphere.publication_journal import begin, main as recovery
    from packsphere.publication_recovery_worker import main as scheduler
    from datetime import datetime, timedelta, timezone

    dsn = f"sqlite:///{tmp_path / 'hybrid.db'}"
    engine = create_engine(dsn)
    Base.metadata.create_all(engine)
    body = b"hybrid"
    digest = hashlib.sha256(body).hexdigest()
    directory = tmp_path / "oci" / "1" / "tools" / "blobs" / "sha256"
    directory.mkdir(parents=True)
    (directory / digest).write_bytes(body)
    with Session(engine) as db:
        db.add(User(id=1, username="owner", password_hash="x"))
        db.add(Tenant(id=1, slug="sample", owner_id=1))
        intent = begin(db, 1, "oci-monolithic:hybrid", digest, len(body), repository="tools")
        intent.updated_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()
    monkeypatch.setenv("PACKSPHERE_STORAGE_BACKEND", "s3")
    monkeypatch.setenv("PACKSPHERE_STORAGE_ROOT", str(tmp_path))
    monkeypatch.setenv("PACKSPHERE_DATABASE_URL", dsn)
    with pytest.raises(SystemExit):
        scheduler(["--once", "--apply-verified"])
    assert recovery(["--oci", "--dry-run"]) == 0
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(LedgerEvent)) == 0
    assert scheduler(["--once", "--oci-only", "--apply-verified"]) == 0
    with Session(engine) as db:
        assert db.scalar(select(LedgerEvent.quantity)) == len(body)
        assert db.scalar(select(PublicationIntent.state)) == "committed"
