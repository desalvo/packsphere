from ephemeral_credentials import TEST_PASSWORD
from packsphere.mirror_job_reports import read_report, write_report
from packsphere.mirror import run_mirror
from fastapi.testclient import TestClient
from packsphere.app import create_app
from packsphere.config import Settings


def test_report_roundtrip_and_allowlist(tmp_path):
    write_report(
        tmp_path,
        7,
        {"status": "running", "event": "file", "bytes_downloaded": 10, "secret": "NEVER", "path": "sensitive"},
    )
    result = read_report(tmp_path, 7)
    assert result == {"status": "running", "event": "file", "bytes_downloaded": 10}
    assert read_report(tmp_path, 8) == {}


def test_report_blocks_symlink(tmp_path):
    root = tmp_path / "mirrors" / ".job-reports"
    root.mkdir(parents=True)
    (root / "2.json").symlink_to(tmp_path / "secret")
    import pytest

    with pytest.raises(ValueError):
        read_report(tmp_path, 2)


def test_mirror_progress_callback_http(tmp_path, monkeypatch):
    from packsphere import mirror

    def fake(entry, stage, budget, progress=None, previous=None):
        (stage / "x.txt").write_text("hi")
        progress({"event": "file", "path": "x.txt", "bytes_downloaded": 2})
        return 2

    monkeypatch.setattr(mirror, "_download_http", fake)
    events = []
    result = run_mirror({"name": "hello", "protocol": "https"}, tmp_path, progress=events.append)
    assert result["files"] == 1
    assert [e["event"] for e in events] == ["file", "download_complete", "published"]


def test_report_api_admin_only(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite'}",
        storage_root=str(tmp_path / "storage"),
        jwt_secret="very-secure-test-secret-for-mirror-reports",
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
    )
    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": TEST_PASSWORD}).json()["access_token"]
        headers = {"Authorization": "Bearer " + token}
        entry = {"name": "mirror1", "protocol": "https", "url": "https://example.org/repo/"}
        assert client.put("/api/admin/mirrors", json={"mirrors": [entry]}, headers=headers).status_code == 200
        job_id = client.post("/api/admin/mirrors/mirror1/run", headers=headers).json()["job_id"]
        write_report(settings.storage_root, job_id, {"status": "running", "files": 2, "bytes_downloaded": 250})
        result = client.get(f"/api/admin/mirrors/jobs/{job_id}/report", headers=headers)
        assert result.status_code == 200 and result.json()["progress"]["bytes_downloaded"] == 250
        assert client.get(f"/api/admin/mirrors/jobs/{job_id}/report").status_code == 401
