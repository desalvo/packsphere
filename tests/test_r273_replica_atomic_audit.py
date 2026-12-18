"""Replica ingress audit is transaction-bound and repeated identical PUT is idempotent."""
import hashlib
from fastapi.testclient import TestClient
from sqlalchemy import select
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import AuditRecord, BackupRecord, make_engine, session_factory


def test_replica_ingress_atomic_audit_and_duplicate(tmp_path):
    token = 'replication-token-' + 'x' * 40
    settings = Settings(database_url=f'sqlite:///{tmp_path / "r.db"}',
                        storage_root=str(tmp_path / 'storage'), jwt_secret='s' * 48,
                        backup_peer_token=token)
    content = b'backup bytes'
    name = 'packsphere-db-20261013T210000Z-aaaaaaaaaaaa.dump'
    headers = {'Authorization': 'Bearer ' + token,
               'X-PackSphere-SHA256': hashlib.sha256(content).hexdigest()}
    with TestClient(create_app(settings)) as client:
        first = client.put('/api/replication/backups/' + name, headers=headers, content=content)
        assert first.status_code == 201, first.text
        duplicate = client.put('/api/replication/backups/' + name, headers=headers, content=content)
        assert duplicate.status_code == 201 and duplicate.json()['duplicate'] is True
    with session_factory(make_engine(settings))() as db:
        assert len(db.scalars(select(BackupRecord).where(BackupRecord.filename == name)).all()) == 1
        assert len(db.scalars(select(AuditRecord).where(AuditRecord.action == 'replication.backup.receive')).all()) == 1


def test_replica_audit_failure_rolls_back_metadata_and_storage(tmp_path, monkeypatch):
    from packsphere import audit as audit_service
    from packsphere.backups import read_file
    import pytest
    token = 'replication-token-' + 'x' * 40
    settings = Settings(database_url=f'sqlite:///{tmp_path / "r.db"}',
                        storage_root=str(tmp_path / 'storage'), jwt_secret='s' * 48,
                        backup_peer_token=token)
    content = b'backup bytes'
    name = 'packsphere-db-20261013T210000Z-bbbbbbbbbbbb.dump'
    headers = {'Authorization': 'Bearer ' + token,
               'X-PackSphere-SHA256': hashlib.sha256(content).hexdigest()}
    def fail(*args, **kwargs):
        raise RuntimeError('audit insertion failed')
    with TestClient(create_app(settings)) as client:
        monkeypatch.setattr(audit_service, 'append_in_business_transaction', fail)
        with pytest.raises(RuntimeError, match='audit insertion failed'):
            client.put('/api/replication/backups/' + name, headers=headers, content=content)
    with session_factory(make_engine(settings))() as db:
        assert not db.scalars(select(BackupRecord).where(BackupRecord.filename == name)).all()
    with pytest.raises((FileNotFoundError, OSError)):
        with read_file(settings, name):
            pass
