import hashlib
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant
from packsphere.publication_journal import begin, recover_verified_oci, recovery_candidates


def test_older_pending_is_not_starved_by_newer_rows(tmp_path):
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id=1, username='admin', password_hash='x'))
        session.add(Tenant(id=1, slug='example', owner_id=1))
        session.commit()
        sha = hashlib.sha256(b'data').hexdigest()
        old = begin(session, 1, 'oci-monolithic:old', sha, 4, repository='repo')
        recent = begin(session, 1, 'oci-monolithic:recent', sha, 4, repository='repo')
        old.updated_at = datetime.now(timezone.utc) - timedelta(hours=2)
        session.commit()
        report = recover_verified_oci(session, tmp_path, older_than_seconds=3600, limit=1)
        assert report['scanned'] == 1
        assert report['items'][0]['id'] == old.id
        assert recovery_candidates(session, tmp_path, older_than_seconds=3600, limit=1)['candidates'][0]['id'] == old.id
