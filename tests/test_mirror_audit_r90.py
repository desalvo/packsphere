import json
import pytest
from packsphere.mirror_audit import audit_all, main
from packsphere.mirror import MirrorError


def test_empty_root(tmp_path):
    assert audit_all(tmp_path)["summary"] == {"total": 0, "ok": 0, "reconcile_required": 0, "invalid": 0}
    assert main(["--root", str(tmp_path)]) == 0


def test_missing_or_symlink_root(tmp_path):
    with pytest.raises(MirrorError):
        audit_all(tmp_path / "missing")
    (tmp_path / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(MirrorError):
        audit_all(tmp_path / "link")


def test_invalid_entries_isolated(tmp_path):
    (tmp_path / "broken").mkdir()
    (tmp_path / "bad-link").symlink_to(tmp_path, target_is_directory=True)
    result = audit_all(tmp_path)
    assert result["summary"]["invalid"] == 2
    assert main(["--root", str(tmp_path)]) == 2
    assert all("error" in item for item in result["mirrors"])


def test_reject_existing_report(tmp_path):
    target = tmp_path / "report.json"
    target.write_text("preserve")
    with pytest.raises(FileExistsError):
        main(["--root", str(tmp_path), "--output", str(target)])
    assert target.read_text() == "preserve"


def test_report_file_private(tmp_path):
    output = tmp_path / "audit.json"
    assert main(["--root", str(tmp_path), "--output", str(output)]) == 0
    assert output.stat().st_mode & 0o777 == 0o600
    assert json.loads(output.read_text())["summary"]["total"] == 0
