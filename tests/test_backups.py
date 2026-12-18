from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import select
from test_core import client, auth  # noqa: F401
from packsphere.backups import create_backup, cleanup, read_file, verify_backup, backup_root
from packsphere.db import make_engine, session_factory, BackupRecord
from packsphere.config import Settings


def test_admin_backup_lifecycle(client):
    h = auth(client)
    assert client.post("/api/admin/backups").status_code == 401
    result = client.post("/api/admin/backups", headers=h)
    assert result.status_code == 201, result.text
    ident = result.json()["id"]
    rows = client.get("/api/admin/backups", headers=h).json()
    assert rows and rows[0]["id"] == ident
    downloaded = client.get(f"/api/admin/backups/{ident}/download", headers=h)
    assert downloaded.status_code == 200 and downloaded.content.startswith(b"SQLite format 3")
    assert client.get("/api/admin/backups/cleanup", headers=h).status_code == 405
    assert client.post("/api/admin/backups/cleanup?dry_run=true", headers=h).json()["backup_ids"] == []
    assert client.delete(f"/api/admin/backups/{ident}", headers=h).json()["deleted"]
    assert client.get(f"/api/admin/backups/{ident}/download", headers=h).status_code == 404


def test_backup_integrity_and_retention(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'main.db'}",
        storage_root=str(tmp_path / "storage"),
        backup_retention_days=7,
        jwt_secret="a" * 48,
    )
    from packsphere.db import Base

    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    ident = create_backup(settings, factory)
    with factory() as db:
        row = db.get(BackupRecord, ident)
        assert verify_backup(settings, row)
        filename = row.filename
    path = backup_root(settings) / filename
    path.write_bytes(b"corrupt")
    with factory() as db:
        assert not verify_backup(settings, db.get(BackupRecord, ident))
    path.unlink()
    with factory.begin() as db:
        r = db.get(BackupRecord, ident)
        r.created_at = datetime.now(timezone.utc) - timedelta(days=30)
    assert cleanup(settings, factory, dry_run=True) == [ident]
    assert cleanup(settings, factory, dry_run=False) == [ident]
    with factory() as db:
        assert db.get(BackupRecord, ident) is None


def test_backup_path_validation(tmp_path):
    from packsphere.backups import delete_file

    settings = Settings(storage_root=str(tmp_path))
    import pytest

    with pytest.raises(ValueError):
        delete_file(settings, "../../secrets")


def test_replica_endpoint_secured_and_idempotent(tmp_path):
    from fastapi.testclient import TestClient
    from packsphere.app import create_app

    token = "replication-token-" + "x" * 40
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'r.db'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="s" * 48,
        backup_peer_token=token,
    )
    content = b"backup bytes"
    import hashlib

    name = "packsphere-db-20261013T210000Z-aaaaaaaaaaaa.dump"
    headers = {"Authorization": "Bearer " + token, "X-PackSphere-SHA256": hashlib.sha256(content).hexdigest()}
    with TestClient(create_app(settings)) as c:
        assert c.put("/api/replication/backups/" + name, content=content).status_code == 401
        assert c.put("/api/replication/backups/" + name, headers=headers, content=b"changed").status_code == 422
        first = c.put("/api/replication/backups/" + name, headers=headers, content=content)
        assert first.status_code == 201, first.text
        assert c.put("/api/replication/backups/" + name, headers=headers, content=content).json()["duplicate"]
        headers["X-PackSphere-SHA256"] = "f" * 64
        assert c.put("/api/replication/backups/" + name, headers=headers, content=b"other").status_code == 422
