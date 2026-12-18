import json
import os
from pathlib import Path
import pytest
from packsphere.recovery_drill import write_report, verify_report


def _result():
    return {
        "format": "packsphere-recovery-drill-v1",
        "rehearsal_verified": True,
        "services_activated": False,
        "secrets_activated": False,
        "s3_restored": False,
        "ready_for_manual_activation": False,
        "staged_files": 3,
    }


def test_report_roundtrip(tmp_path):
    p = tmp_path / "report.json"
    data = write_report(_result(), p)
    assert verify_report(p) == data
    assert p.stat().st_mode & 0o777 == 0o600


def test_no_overwrite(tmp_path):
    p = tmp_path / "report.json"
    write_report(_result(), p)
    with pytest.raises(FileExistsError):
        write_report(_result(), p)


def test_tamper(tmp_path):
    p = tmp_path / "report.json"
    write_report(_result(), p)
    data = json.loads(p.read_text())
    data["result"]["staged_files"] += 1
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        verify_report(p)


def test_symlink_denied(tmp_path):
    p = tmp_path / "report.json"
    write_report(_result(), p)
    link = tmp_path / "link"
    link.symlink_to(p)
    with pytest.raises(OSError):
        verify_report(link)


def test_active_claim_denied(tmp_path):
    result = _result()
    result["services_activated"] = True
    with pytest.raises(ValueError):
        write_report(result, tmp_path / "report.json")


def test_truncated_denied(tmp_path):
    p = tmp_path / "report.json"
    write_report(_result(), p)
    p.write_bytes(p.read_bytes()[:30])
    with pytest.raises((ValueError, json.JSONDecodeError)):
        verify_report(p)
