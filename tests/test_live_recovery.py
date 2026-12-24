"""Destructive only to fresh, disposable fixtures on local loopback services."""

import hashlib
import json
import os
import secrets
from time import monotonic
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from ephemeral_credentials import TEST_PASSWORD
from packsphere import offline_bundle, postgres_online_backup, s3_recovery
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.storage import PosixStore
from packsphere.writer_fencing import WriterFenceBusy, writer_lock_key
from test_core import auth


def _registry(client, headers):
    result = client.post(
        "/api/tenants/default/credentials",
        headers=headers,
        json={"label": "recovery", "scope": "publish", "lifetime_minutes": 15},
    )
    assert result.status_code == 201, result.text
    return {"Authorization": "Bearer " + result.json()["token"]}


def _local_db(value):
    url = make_url(value)
    assert url.host == "127.0.0.1" and url.get_backend_name() == "postgresql"
    assert not url.password and not url.query and url.database
    return url.set(drivername="postgresql").render_as_string()


def test_restore_disposable_postgres_posix_s3(tmp_path, monkeypatch):
    source = os.getenv("PACKSPHERE_TEST_POSTGRES_URL")
    target = os.getenv("PACKSPHERE_TEST_RESTORE_URL")
    endpoint = os.getenv("PACKSPHERE_TEST_S3_URL")
    if not (source and target and endpoint):
        pytest.skip("Requires two empty local disposable databases and two isolated S3 buckets")
    import boto3

    assert urlsplit(endpoint).hostname == "127.0.0.1"
    source_url, target_url = map(_local_db, (source, target))
    assert make_url(source).database != make_url(target).database
    for value in (source, target):
        engine = create_engine(value)
        try:
            with engine.connect() as c:
                assert not c.scalar(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"))
        finally:
            engine.dispose()
    src, dst = "ps327-source", "ps327-target"
    client = boto3.client("s3", endpoint_url=endpoint)
    for bucket in [src, dst]:
        assert client.list_objects_v2(Bucket=bucket)["KeyCount"] == 0
    resource = secrets.token_hex(12)
    monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", resource)
    root = tmp_path / "origin"
    settings = Settings(
        database_url=source,
        storage_root=str(root),
        storage_backend="s3",
        s3_bucket=src,
        s3_endpoint_url=endpoint,
        s3_region=os.environ["AWS_DEFAULT_REGION"],
        s3_encryption="none",
        jwt_secret=secrets.token_urlsafe(48),
        bootstrap_password=TEST_PASSWORD,
    )
    file_bytes = secrets.token_bytes(20000)
    layer = secrets.token_bytes(26000)
    digest = "sha256:" + hashlib.sha256(layer).hexdigest()
    with TestClient(create_app(settings)) as app:
        assert app.get("/readyz").status_code == 200
        hdr = auth(app)
        lock_engine = create_engine(source)
        try:
            with lock_engine.begin() as freeze:
                freeze.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": writer_lock_key(resource)})
                blocked = app.post(
                    "/api/tenants/default/artifacts/frozen.bin", headers=hdr, files={"file": ("frozen.bin", file_bytes)}
                )
                assert blocked.status_code == 503
                assert app.post("/api/admin/jobs/backup", headers=hdr).status_code == 503
                assert (
                    app.patch("/api/admin/settings/limits", headers=hdr, json={"max_concurrent_jobs": 2}).status_code
                    == 503
                )
                assert app.post("/v2/default/image/blobs/uploads/", headers=hdr).status_code == 503
                assert app.get("/files/default/test.bin", headers=hdr).status_code == 503
                assert client.list_objects_v2(Bucket=src)["KeyCount"] == 0
        finally:
            lock_engine.dispose()
        upload = app.post(
            "/api/tenants/default/artifacts/test.bin", headers=hdr, files={"file": ("test.bin", file_bytes)}
        )
        assert upload.status_code == 201, upload.text
        token = _registry(app, hdr)
        upload = app.post("/v2/default/image/blobs/uploads/?digest=" + digest, headers=token, content=layer)
        assert upload.status_code == 201, upload.text
        assert app.get("/files/default/test.bin", headers=hdr).content == file_bytes
        assert app.get("/v2/default/image/blobs/" + digest, headers=token).content == layer

    # No app or scheduler running during the coordinated, single-host capture.
    start = monotonic()
    config = tmp_path / "site.json"
    config.write_text(json.dumps({"site_name": "recovery test"}))
    dump = tmp_path / "source.dump"
    bundle = tmp_path / "recovery.tar"
    exported = tmp_path / "export"
    engine = create_engine(source)
    try:
        with engine.begin() as freeze:
            freeze.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": writer_lock_key(resource)})
            store = PosixStore(root, fencing_engine=engine, fencing_resource=resource)
            with pytest.raises(WriterFenceBusy):
                store.put(1, hashlib.sha256(file_bytes).hexdigest(), config)
            assert postgres_online_backup.create(dump, database_url=source_url)["complete"]
            offline_bundle.create(dump, root, bundle, quiesced=True, configuration=config)
            manifest = s3_recovery.export_s3(client, src, exported, verify_source_after=True)
            assert manifest["total_bytes"] == len(file_bytes)
    finally:
        engine.dispose()
    capture = monotonic() - start
    start = monotonic()
    restored = tmp_path / "restored"
    offline_bundle.restore(bundle, restored)
    assert json.loads((restored / "configuration.json").read_text()) == json.loads(config.read_text())
    assert postgres_online_backup.restore(restored / "database.dump", target_database_url=target_url)["complete"]
    with pytest.raises(postgres_online_backup.OnlineBackupError, match="empty"):
        postgres_online_backup.restore(restored / "database.dump", target_database_url=target_url)

    original = client.put_object

    def lost_response(**kwargs):
        original(**kwargs)
        raise ConnectionError("lost confirmation after object publication")

    with monkeypatch.context() as patch:
        patch.setattr(client, "put_object", lost_response)
        with pytest.raises(ConnectionError):
            s3_recovery.restore_s3(client, dst, exported)
    retry = s3_recovery.restore_s3(client, dst, exported, resume=True)
    assert retry["objects"] == 0 and retry["reused"] == 1
    s3_recovery.verify_target_s3(client, dst, exported, strict=True)
    other = settings.model_copy(
        update={
            "database_url": target,
            "storage_root": str(restored / "artifacts"),
            "s3_bucket": dst,
            "bootstrap_password": "",
        }
    )
    with TestClient(create_app(other)) as app:
        assert app.get("/readyz").status_code == 200
        header = auth(app)
        assert app.get("/files/default/test.bin", headers=header).content == file_bytes
        assert app.get("/v2/default/image/blobs/" + digest, headers=token).content == layer
    print(f"isolated capture={capture:.3f}s restore-to-read={monotonic() - start:.3f}s recovered=2/2")
