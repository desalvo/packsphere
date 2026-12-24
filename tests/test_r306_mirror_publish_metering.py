"""r306 regression: authenticated mirror diagnostics and successful publish metering."""

from fastapi.testclient import TestClient
from ephemeral_credentials import TEST_JWT_SECRET, TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.mirror_job_reports import write_report


def test_authenticated_mirror_report_download(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret=TEST_JWT_SECRET,
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).json()["access_token"]
        headers = {"Authorization": "Bearer " + token}
        assert (
            client.put(
                "/api/admin/mirrors",
                json={"mirrors": [{"name": "mirror1", "protocol": "https", "url": "https://example.org/repo/"}]},
                headers=headers,
            ).status_code
            == 200
        )
        job_id = client.post("/api/admin/mirrors/mirror1/run", headers=headers).json()["job_id"]
        write_report(settings.storage_root, job_id, {"status": "running", "files": 2, "secret": "must-not-leak"})
        url = f"/api/admin/mirrors/jobs/{job_id}/download"
        assert client.get(url).status_code == 401
        result = client.get(url, headers=headers)
        assert result.status_code == 200
        assert result.json()["progress"]["files"] == 2
        assert "secret" not in result.text
        assert result.headers["content-disposition"].endswith(f'mirror-job-{job_id}.json"')


def test_gui_download_uses_authorized_fetch_not_navigation():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "packsphere/static/site.js").read_text()
    # Limit checks to the report action so another authorized download cannot mask a regression.
    action = js.split("async function downloadMirrorReport", 1)[1].split("async function refreshMirrorJobs", 1)[0]
    compact = "".join(action.split())
    assert "fetch(`/api/admin/mirrors/jobs/${jobId}/download`" in compact
    assert "Authorization:'Bearer'+token" in compact
    assert "redirect:'error'" in compact
    assert "window.location" not in action
    assert "URL.createObjectURL(blob)" in action and "URL.revokeObjectURL(url)" in action
    assert "downloadMirrorReport(job.id, button)" in js


def test_publish_metering_code_uses_generation_identity():
    from pathlib import Path

    app = "".join((Path(__file__).resolve().parents[1] / "packsphere/app.py").read_text().split()).replace('"', "'")
    assert app.count("account_repository_publish(db,tenant.id,result)") == 2
    assert "f'repository-publish:{tenant_id}:{generation}'" in app
    assert "'publish_jobs',1" in app
