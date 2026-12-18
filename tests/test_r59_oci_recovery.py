import hashlib
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant
from packsphere.publication_journal import begin, recover_verified_oci


def test_oci_recovery_verified_and_legacy_preserved(tmp_path):
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username='admin', password_hash='x'))
        db.add(Tenant(id=1, slug='example', owner_id=1))
        db.commit()
        content = b'valid published blob'
        digest = hashlib.sha256(content).hexdigest()
        good = begin(db, 1, 'oci-monolithic:new', digest, len(content), repository='demo')
        legacy = begin(db, 1, 'oci-monolithic:old', digest, len(content))
        db.commit()
        target = tmp_path / 'oci' / '1' / 'demo' / 'blobs' / 'sha256'
        target.mkdir(parents=True)
        (target / digest).write_bytes(content)
        preview = recover_verified_oci(db, tmp_path, older_than_seconds=0)
        assert preview['verified'] == 1
        assert preview['committed'] == 0
        assert recover_verified_oci(db, tmp_path, older_than_seconds=0, dry_run=False)['committed'] == 1
        db.commit()
        db.refresh(good)
        db.refresh(legacy)
        assert good.state == 'committed'
        assert legacy.state == 'prepared'
        assert recover_verified_oci(db, tmp_path, older_than_seconds=0, dry_run=False)['committed'] == 0


def test_oci_recovery_rejects_corruption_and_wrong_repository(tmp_path):
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=1, username='admin', password_hash='x'))
        db.add(Tenant(id=1, slug='example', owner_id=1))
        db.commit()
        expected = b'expected'
        digest = hashlib.sha256(expected).hexdigest()
        row = begin(db, 1, 'oci-resumable:test', digest, len(expected), repository='another')
        db.commit()
        target = tmp_path / 'oci' / '1' / 'demo' / 'blobs' / 'sha256'
        target.mkdir(parents=True)
        (target / digest).write_bytes(expected)
        report = recover_verified_oci(db, tmp_path, older_than_seconds=0, dry_run=False)
        assert report['committed'] == 0
        target = tmp_path / 'oci' / '1' / 'another' / 'blobs' / 'sha256'
        target.mkdir(parents=True)
        (target / digest).write_bytes(b'altered!')
        report = recover_verified_oci(db, tmp_path, older_than_seconds=0, dry_run=False)
        assert report['items'][0]['condition'] == 'digest_mismatch'
        assert row.state == 'prepared'
