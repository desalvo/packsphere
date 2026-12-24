from datetime import timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue, claim, renew, finish, utcnow
from packsphere.app import create_app
from packsphere.config import Settings
from fastapi.testclient import TestClient
from ephemeral_credentials import TEST_JWT_SECRET, TEST_PASSWORD


def test_expired_owner_cannot_finish_without_recovery(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'expired.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        jid = enqueue(db, "backup", {})
        job = claim(db)
        token = job.lease_token
        job.lease_until = utcnow() - timedelta(seconds=1)
        db.commit()
        assert not renew(db, jid, token=token)
        assert not finish(db, jid, token=token)
        assert db.get(GlobalJob, jid).status == "running"


def test_frontend_version_resolves_from_server(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        storage_root=str(tmp_path / "data"),
        jwt_secret=TEST_JWT_SECRET,
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        html = client.get("/").text
        assert "loading…" in html
        assert "0.1.0-r24" not in html
        assert client.get("/healthz").json()["revision"] == __import__("packsphere").REVISION
