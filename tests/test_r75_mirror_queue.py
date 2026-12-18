from fastapi.testclient import TestClient
from sqlalchemy import select
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import make_engine, session_factory, GlobalJob


def test_mirror_queue_history_retry_and_authorization(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'jobs.db'}",
        storage_root=str(tmp_path / "store"),
        jwt_secret="secure-admin-mirror-job-test-secret-001",
        bootstrap_user="admin",
        bootstrap_password="StrongPassword123!",
    )
    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": "StrongPassword123!"}).json()[
            "access_token"
        ]
        headers = {"Authorization": "Bearer " + token}
        entry = {"name": "mirror1", "protocol": "https", "url": "https://example.org/repo/"}
        assert client.put("/api/admin/mirrors", headers=headers, json={"mirrors": [entry]}).status_code == 200
        response = client.post("/api/admin/mirrors/mirror1/run?dry_run=true", headers=headers)
        assert response.status_code == 202
        job_id = response.json()["job_id"]
        assert client.get("/api/admin/mirrors/jobs", headers=headers).json()["jobs"][0]["id"] == job_id
        assert client.post(f"/api/admin/mirrors/jobs/{job_id}/retry", headers=headers).status_code == 409
        dbfactory = session_factory(make_engine(settings))
        with dbfactory() as db:
            job = db.get(GlobalJob, job_id)
            job.status = "failed"
            job.last_error = "upstream unavailable"
            db.commit()
        assert (
            client.get("/api/admin/mirrors/jobs?mirror=mirror1", headers=headers).json()["jobs"][0]["last_error"]
            == "upstream unavailable"
        )
        retry = client.post(f"/api/admin/mirrors/jobs/{job_id}/retry", headers=headers)
        assert retry.status_code == 202 and retry.json()["job_id"] != job_id
        assert (
            client.post(
                "/api/users", headers=headers, json={"username": "reader", "password": "StrongPassword123!"}
            ).status_code
            == 201
        )
        rt = client.post("/api/login", json={"username": "reader", "password": "StrongPassword123!"}).json()[
            "access_token"
        ]
        rh = {"Authorization": "Bearer " + rt}
        assert client.get("/api/admin/mirrors/jobs", headers=rh).status_code == 403
        assert client.post(f"/api/admin/mirrors/jobs/{job_id}/retry", headers=rh).status_code == 403
        assert client.get("/api/admin/mirrors/jobs?limit=101", headers=headers).status_code == 422
