import json, os, time
import pytest
from packsphere.mirror_job_reports import write_report, read_report, prune_reports, download_report


def test_diagnostic_download_only_allowed(tmp_path):
    write_report(
        tmp_path,
        31,
        {"status": "running", "bytes_downloaded": 42, "url": "https://private:password@host/", "token": "secret"},
    )
    payload = download_report(tmp_path, 31)
    assert json.loads(payload)["progress"]["bytes_downloaded"] == 42
    assert b"password" not in payload and b"secret" not in payload


def test_diagnostic_retention_preserves_new_and_ignores_symlink(tmp_path):
    write_report(tmp_path, 1, {"status": "completed"})
    write_report(tmp_path, 2, {"status": "completed"})
    root = tmp_path / "mirrors" / ".job-reports"
    old = root / "1.json"
    now = time.time()
    os.utime(old, (now - 40 * 86400, now - 40 * 86400))
    (root / "3.json").symlink_to(old)
    assert prune_reports(tmp_path, older_than_days=30, now=now) == 1
    assert not old.exists()
    assert (root / "2.json").exists()
    assert (root / "3.json").is_symlink()


def test_diagnostic_missing_and_invalid(tmp_path):
    assert download_report(tmp_path, 123) is None
    with pytest.raises(ValueError):
        prune_reports(tmp_path, older_than_days=0)
    with pytest.raises(ValueError):
        download_report(tmp_path, -3)
