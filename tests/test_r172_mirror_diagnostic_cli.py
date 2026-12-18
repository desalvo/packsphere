import json
import os
import time
from pathlib import Path
import pytest
from packsphere import mirror_job_reports as reports


def test_lifecycle_cli(tmp_path, capsys):
    reports.write_report(tmp_path, 12, {"status": "running", "event": "download", "secret": "never"})
    assert reports.main(["--root", str(tmp_path), "show", "12"]) == 0
    assert json.loads(capsys.readouterr().out)["progress"] == {"status": "running", "event": "download"}
    assert reports.main(["--root", str(tmp_path), "list"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["job_id"] == 12
    path = reports.report_dir(tmp_path) / "12.json"
    past = time.time() - 40 * 86400
    os.utime(path, (past, past))
    assert reports.main(["--root", str(tmp_path), "prune", "--older-than-days", "30"]) == 0
    assert path.exists()
    assert json.loads(capsys.readouterr().out)["dry_run"]
    assert reports.main(["--root", str(tmp_path), "prune", "--older-than-days", "30", "--confirm"]) == 0
    assert not path.exists()


def test_symlink_and_special_rejected(tmp_path):
    directory = reports.report_dir(tmp_path)
    (directory / "1.json").symlink_to(tmp_path / "outside")
    with pytest.raises(ValueError):
        reports.read_report(tmp_path, 1)
    (directory / "1.json").unlink()
    os.mkfifo(directory / "1.json")
    with pytest.raises(ValueError):
        reports.read_report(tmp_path, 1)


def test_oversized_and_invalid_rejected(tmp_path):
    directory = reports.report_dir(tmp_path)
    (directory / "2.json").write_text("x" * 17000)
    with pytest.raises(ValueError):
        reports.read_report(tmp_path, 2)
    (directory / "2.json").write_text("[]")
    with pytest.raises(ValueError):
        reports.read_report(tmp_path, 2)


def test_missing_root_is_readonly(tmp_path):
    assert reports.read_report(tmp_path, 5) == {}
    assert reports.list_reports(tmp_path) == []
    assert reports.prune_reports(tmp_path) == 0
    assert not (tmp_path / "mirrors").exists()


def test_retention_skips_symlink_and_nonreport(tmp_path):
    directory = reports.report_dir(tmp_path)
    outside = tmp_path / "outside"
    outside.write_text("keep")
    (directory / "3.json").symlink_to(outside)
    (directory / "other.json").write_text("keep")
    assert reports.prune_reports(tmp_path, now=time.time() + 100 * 86400) == 0
    assert outside.read_text() == "keep"
