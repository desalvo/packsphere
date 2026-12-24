"""Lifecycle mutations use isolated tenant data, private schemas and disposable storage."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, datetime, timezone
import hashlib
import os
from urllib.parse import urlsplit
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from ephemeral_credentials import TEST_PASSWORD, fresh_password
from metering_lab import isolated_metering_db
from test_core import auth

from packsphere import app, audit, file_lifecycle, storage_integration, usage_metering
from packsphere.artifact_reconcile import inspect_tenant
from packsphere.config import Settings
from packsphere.db import (
    ApiCredential,
    Artifact,
    ArtifactTrash,
    AuditRecord,
    LedgerEvent,
    RetiredTenant,
    StorageDelta,
    Tenant,
)
from packsphere.storage import object_key

API = "/api/tenants/lifecycle"


@pytest.fixture
def lab(tmp_path, monkeypatch, request):
    root = tmp_path / "store"
    with isolated_metering_db(tmp_path) as engine:
        monkeypatch.setattr(app, "make_engine", lambda settings: engine)
        if engine.dialect.name == "postgresql":
            monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", "isolated-lifecycle")
        options = {}
        endpoint = os.getenv("PACKSPHERE_TEST_S3_URL")
        if endpoint and "shared_digest" in request.node.name:
            import boto3

            assert urlsplit(endpoint).hostname == "127.0.0.1"
            backend = boto3.client("s3", endpoint_url=endpoint)
            assert backend.list_objects_v2(Bucket="ps327-source")["KeyCount"] == 0
            options = dict(
                storage_backend="s3",
                s3_bucket="ps327-source",
                s3_endpoint_url=endpoint,
                s3_region=os.environ["AWS_DEFAULT_REGION"],
                s3_encryption="none",
            )
        settings = Settings(
            storage_root=str(root),
            jwt_secret="test-lifecycle-local-only-123456789",
            bootstrap_user="admin",
            bootstrap_password=TEST_PASSWORD,
            max_upload_bytes=10000,
            **options,
        )
        with TestClient(app.create_app(settings)) as client:
            headers = auth(client)
            tenant = client.post("/api/tenants", headers=headers, json={"slug": "lifecycle", "quota_bytes": 12})
            assert tenant.status_code == 201, tenant.text
            yield client, headers, sessionmaker(engine, expire_on_commit=False), root, tenant.json()["id"]


def upload(client, headers, name="demo", data=b"demo"):
    result = client.post(f"{API}/artifacts/{name}", headers=headers, files={"file": (name, data)})
    assert result.status_code == 201, result.text
    return {**headers, "If-Match": result.json()["sha256"]}


def expire(factory, tenant_id):
    with factory.begin() as db:
        for entry in db.scalars(select(ArtifactTrash).filter_by(tenant_id=tenant_id)):
            entry.purge_after = datetime.now(timezone.utc) - timedelta(days=1)


def test_replace_then_delete_restore_and_replay(lab):
    client, headers, factory, root, tid = lab
    h = upload(client, headers, data=b"x" * 12)
    path = API + "/artifacts/demo"
    assert client.delete(path, headers=headers).status_code == 428
    assert client.delete(path, headers={**h, "If-Match": "*"}).status_code == 412
    assert client.put(path, headers=h, files={"file": ("a", b"X" * 13)}).status_code == 413
    assert client.get(API + "/trash", headers=headers).json() == []
    assert client.get("/files/lifecycle/demo", headers=headers).content == b"x" * 12
    response = client.put(path, headers=h, files={"file": ("a", b"X" * 11)})
    assert response.status_code == 200, response.text
    assert response.json()["visibility"] == "private"
    assert client.get("/files/lifecycle/demo").status_code == 401
    assert client.delete(path, headers=h).status_code == 412
    current = {**headers, "If-Match": '"' + response.json()["sha256"] + '"'}
    assert not client.put(path, headers=current, files={"file": ("a", b"X" * 11)}).json()["changed"]
    trash_id = response.json()["trash_id"]
    restore = f"{API}/trash/{trash_id}/restore"
    assert client.post(restore, headers=headers).status_code == 409
    assert client.delete(path, headers=current).status_code == 200
    assert client.get(API + "/usage", headers=headers).json()["storage_bytes"] == 0
    assert client.get("/files/lifecycle/demo", headers=headers).status_code == 404
    assert client.post(restore, headers=headers).status_code == 200
    assert client.post(restore, headers=headers).status_code == 404
    usage = client.get(API + "/usage", headers=headers).json()
    assert usage["storage_bytes"] == 12 and usage["ledger_totals"]["upload_bytes"] == 23
    assert client.get("/files/lifecycle/demo", headers=headers).content == b"x" * 12
    with factory() as db:
        report = inspect_tenant(db, root, tid)
        assert report["healthy"] and report["retained"] == 1
        actions = set(db.scalars(select(AuditRecord.action).filter_by(tenant_id=tid)))
        assert {"tenant.artifact.replace", "tenant.artifact.delete", "tenant.artifact.restore"} <= actions


def test_shared_digest_preserved_until_last_reference_expires(lab):
    client, headers, factory, root, tid = lab
    h = upload(client, headers, "one")
    upload(client, headers, "two")
    deleted = client.delete(API + "/artifacts/one", headers=h)
    assert deleted.status_code == 200
    assert client.post(API + "/trash/purge", headers=headers, json={"dry_run": False}).json()["purged"] == 0
    expire(factory, tid)
    path = API + "/trash/" + deleted.json()["id"] + "/restore"
    assert client.post(path, headers=headers).status_code == 410
    preview = client.post(API + "/trash/purge", headers=headers, json={}).json()
    assert preview["matched"] == 1 and preview["purged"] == 0
    for name in ("one", "two"):
        if name == "two":
            assert client.delete(API + "/artifacts/two", headers=h).status_code == 200
            expire(factory, tid)
        result = client.post(API + "/trash/purge", headers=headers, json={"dry_run": False})
        assert result.status_code == 200 and result.json()["purged"] == 1
        if name == "one":
            assert client.get("/files/lifecycle/two", headers=headers).content == b"demo"
    endpoint = os.getenv("PACKSPHERE_TEST_S3_URL")
    if endpoint:
        import boto3

        assert not boto3.client("s3", endpoint_url=endpoint).list_objects_v2(
            Bucket="ps327-source", Prefix=object_key(tid, h["If-Match"])
        )["KeyCount"]
    else:
        assert not (root / str(tid) / h["If-Match"]).exists()
    assert client.get(API + "/trash", headers=headers).json() == []


def test_retention_rollback_isolation_and_quota_recovery(lab):
    client, headers, factory, root, tid = lab
    h = upload(client, headers)
    with patch.object(audit, "append_in_business_transaction", side_effect=RuntimeError("audit down")):
        with pytest.raises(RuntimeError, match="audit down"):
            client.delete(API + "/artifacts/demo", headers=h)
    with factory.begin() as db:
        item = db.scalar(select(Artifact).filter_by(tenant_id=tid))
        assert not db.scalar(select(ArtifactTrash).filter_by(tenant_id=tid))
        item.created_at = datetime.now(timezone.utc) - timedelta(days=91)
    preview = client.post(API + "/retention", headers=headers, json={"older_than_days": 90}).json()
    assert preview["matched"] == 1 and preview["removed"] == 0
    assert client.post(API + "/retention", headers=headers, json={"older_than_days": 0}).status_code == 422
    assert (
        client.post(API + "/retention", headers=headers, json={"older_than_days": 90, "dry_run": False}).json()[
            "removed"
        ]
        == 1
    )
    entry = client.get(API + "/trash", headers=headers).json()[0]
    assert entry["reason"] == "retention"
    upload(client, headers, "other", b"A" * 12)
    restore = "/trash/" + entry["id"] + "/restore"
    assert client.post(API + restore, headers=headers).status_code == 413
    assert client.post("/api/tenants/default" + restore, headers=headers).status_code == 404


def test_owner_only_and_empty_retirement(lab):
    client, headers, factory, root, tid = lab
    credentials = {"username": "publisher", "password": fresh_password()}
    assert client.post("/api/users", headers=headers, json=credentials).status_code == 201
    assert (
        client.post(API + "/members", headers=headers, json={"username": "publisher", "role": "publisher"}).status_code
        == 201
    )
    other = {"Authorization": "Bearer " + client.post("/api/login", json=credentials).json()["access_token"]}
    h = upload(client, headers)
    assert client.delete(API + "/artifacts/demo", headers={**other, "If-Match": h["If-Match"]}).status_code == 403
    assert client.get(API + "/trash", headers=other).status_code == 403
    confirm = {"confirm_slug": "lifecycle"}
    assert client.post(API + "/retire", headers=other, json=confirm).status_code == 403
    assert client.post(API + "/retire", headers=headers, json=confirm).status_code == 409
    assert client.delete(API + "/artifacts/demo", headers=h).status_code == 200
    assert client.post(API + "/retire", headers=headers, json=confirm).status_code == 409
    expire(factory, tid)
    assert client.post(API + "/trash/purge", headers=headers, json={"dry_run": False}).status_code == 200
    token = client.post(
        API + "/credentials", headers=headers, json={"label": "CI", "scope": "upload", "lifetime_minutes": 15}
    )
    assert token.status_code == 201
    assert client.post(API + "/retire", headers=headers, json={"confirm_slug": "other"}).status_code == 409
    result = client.post(API + "/retire", headers=headers, json=confirm)
    assert result.status_code == 200, result.text
    assert client.get(API + "/artifacts", headers=headers).status_code == 404
    assert not any(row["slug"] == "lifecycle" for row in client.get("/api/tenants", headers=headers).json())
    assert client.post("/api/tenants", headers=headers, json={"slug": "lifecycle"}).status_code == 409
    with factory() as db:
        assert db.get(RetiredTenant, tid) and db.get(Tenant, tid)
        assert db.scalar(select(ApiCredential).filter_by(tenant_id=tid)).revoked
        assert db.scalar(select(AuditRecord).filter_by(tenant_id=tid, action="tenant.retire"))


def test_signed_deltas_and_crash_resume(lab, monkeypatch):
    client, headers, factory, root, tid = lab
    clock = [datetime(2026, 1, 1, 0, 45, tzinfo=timezone.utc)]
    for module in (storage_integration, usage_metering, file_lifecycle):
        monkeypatch.setattr(module, "lease_now", lambda db: clock[0])
    h = upload(client, headers, data=b"12345678")
    storage_integration.sample_integrated(factory, root)
    clock[0] = clock[0].replace(hour=1, minute=15)
    entry = client.delete(API + "/artifacts/demo", headers=h).json()
    clock[0] = clock[0].replace(minute=45)
    assert client.post(API + "/trash/" + entry["id"] + "/restore", headers=headers).status_code == 200
    with factory() as db:
        assert sorted(db.scalars(select(StorageDelta.byte_count).filter_by(tenant_id=tid))) == [-8, 8]
    clock[0] = clock[0].replace(hour=2)
    storage_integration.sample_integrated(factory, root)
    storage_integration.sample_integrated(factory, root)
    with factory() as db:
        assert list(db.scalars(select(LedgerEvent.quantity).filter_by(tenant_id=tid, kind="storage_byte_hours"))) == [4]


def test_simultaneous_replacements_have_one_winner(lab):
    client, headers, factory, root, tid = lab
    h = upload(client, headers)

    def replace(contents):
        return client.put(API + "/artifacts/demo", headers=h, files={"file": ("demo", contents)})

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(replace, [b"ABC", b"DEF"]))
    assert sorted(result.status_code for result in results) == [200, 412]
    assert len(client.get(API + "/trash", headers=headers).json()) == 1
    with factory() as db:
        assert db.scalar(select(Artifact).filter_by(tenant_id=tid)).sha256 in {
            hashlib.sha256(data).hexdigest() for data in [b"ABC", b"DEF"]
        }


def test_corrupt_storage_and_symlink_purge_fail_closed(lab):
    client, headers, factory, root, tid = lab
    h = upload(client, headers)
    key = h["If-Match"]
    target = root / str(tid) / key
    entry = client.delete(API + "/artifacts/demo", headers=h).json()
    target.write_bytes(b"corrupt")
    assert client.post(API + "/trash/" + entry["id"] + "/restore", headers=headers).status_code == 409
    expire(factory, tid)
    target.unlink()
    protected = root / "elsewhere"
    protected.write_bytes(b"demo")
    target.symlink_to(protected)
    response = client.post(API + "/trash/purge", headers=headers, json={"dry_run": False})
    assert response.status_code == 503
    assert target.is_symlink() and protected.read_bytes() == b"demo"
    assert client.get(API + "/trash", headers=headers).json()[0]["id"] == entry["id"]
    # Recover a crash after a successful unlink and before the DB commit.
    target.unlink()
    assert client.post(API + "/trash/purge", headers=headers, json={"dry_run": False}).json()["purged"] == 1
    assert client.post(API + "/trash/purge", headers=headers, json={"dry_run": False}).json()["purged"] == 0


def test_recycled_legacy_sqlite_ids_preserve_historical_uploads(tmp_path, monkeypatch):
    from packsphere.db import Usage

    monkeypatch.delenv("PACKSPHERE_TEST_POSTGRES_URL", raising=False)
    with isolated_metering_db(tmp_path) as engine, sessionmaker(engine).begin() as db:
        item = Artifact(id=7, tenant_id=1, name="new.bin", sha256="d" * 64, size=6)
        db.add(Usage(tenant_id=1, kind="upload_bytes", bytes=3, reference="upload:7"))
        db.flush()
        file_lifecycle.account_artifact_upload(db, item)
        db.flush()
        refs = set(db.scalars(select(Usage.reference)))
        assert len(refs) == 2 and "upload:7" in refs
        event = db.scalar(select(LedgerEvent))
        assert event.event_key.startswith("artifact-upload:7:") and event.quantity == 6


def test_shared_digest_accounting_after_storage_and_audit_fault(lab):
    """Replay two failed transactions after the backend has accepted the same object."""
    from packsphere.db import OutboxEvent
    from packsphere.outbox import validate_usage_event

    client, headers, factory, _, tid = lab
    token = client.post(
        API + "/credentials", headers=headers, json={"label": "verify", "scope": "publish", "lifetime_minutes": 15}
    ).json()["token"]
    publisher = {"Authorization": "Bearer " + token}
    payload = b"demo"
    for index, (route, principal) in enumerate(((API, headers), ("/api/ci/lifecycle", publisher))):
        url = route + "/artifacts/part" + str(index)
        with patch.object(audit, "append_in_business_transaction", side_effect=RuntimeError("audit unavailable")):
            with pytest.raises(RuntimeError, match="audit unavailable"):
                client.post(url, headers=principal, files={"file": ("sample", payload)})
        with factory() as db:
            for model in (Artifact, LedgerEvent, OutboxEvent):
                assert len(db.scalars(select(model).filter_by(tenant_id=tid)).all()) == index
        for expected in [201, 409]:
            assert client.post(url, headers=principal, files={"file": ("sample", payload)}).status_code == expected
    digest = hashlib.sha256(payload).hexdigest()
    target = "/v2/lifecycle/demo/blobs/uploads/?digest=sha256:" + digest
    assert client.post(target, headers=publisher, content=payload).status_code == 201
    assert client.post(API + "/artifacts/over", headers=headers, files={"file": ("x", b"x")}).status_code == 413
    with factory() as db:
        events = db.scalars(select(LedgerEvent).filter_by(tenant_id=tid)).all()
        outbox = db.scalars(select(OutboxEvent).filter_by(tenant_id=tid)).all()
        assert len(outbox) == len(events) == 3
        assert {o.event_key for o in outbox} == {"ledger:" + e.event_key for e in events}
        for event in outbox:
            validate_usage_event(db, event)
        audit_rows = db.scalars(select(AuditRecord)).all()
        ids = {row.request_id for row in audit_rows}
        intents = {k.removesuffix(":intent") + ":outcome" for k in ids if k.endswith(":intent")}
        assert intents and intents <= ids
        assert {409, 413, 500} <= {row.status_code for row in audit_rows if row.request_id in intents}
    usage = client.get(API + "/usage", headers=headers).json()
    assert usage["quota_bytes"] == usage["storage_bytes"] == sum(usage["storage_breakdown"].values()) == 12
    assert usage["upload_bytes"] == usage["ledger_totals"]["upload_bytes"] == 12
    estimate = client.get(API + "/billing/estimate?plan=developer", headers=headers).json()
    assert next(i for i in estimate["lines"] if i["metric"] == "upload_bytes")["quantity"] == 12
