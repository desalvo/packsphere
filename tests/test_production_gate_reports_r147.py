"""Integrity binding of production gate claims to report files."""

from datetime import datetime, timezone
import hashlib
from packsphere.production_gates import REQUIRED, evaluate

NOW = datetime(2026, 10, 15, tzinfo=timezone.utc)


def evidence(content):
    row = {
        "passed": True,
        "verifier": "local-test",
        "run_id": "local:1",
        "sha256": hashlib.sha256(content).hexdigest(),
        "report_file": "proof.json",
        "verified_at": NOW.isoformat(),
    }
    return {domain: {check: dict(row) for check in checks} for domain, checks in REQUIRED.items()}


def test_matches_real_evidence_bytes(tmp_path):
    content = b'{"result":"verified"}'
    (tmp_path / "proof.json").write_bytes(content)
    assert evaluate(evidence(content), now=NOW, report_dir=tmp_path)["ready"]


def test_tampering_fails_every_domain(tmp_path):
    content = b"original"
    (tmp_path / "proof.json").write_bytes(b"modified")
    result = evaluate(evidence(content), now=NOW, report_dir=tmp_path)
    assert not result["ready"]
    assert all(not value["ready"] for value in result["domains"].values())


def test_symlink_and_traversal_fail(tmp_path):
    content = b"ok"
    (tmp_path / "proof.json").symlink_to(tmp_path / "elsewhere")
    assert not evaluate(evidence(content), now=NOW, report_dir=tmp_path)["ready"]
    data = evidence(content)
    for checks in data.values():
        for row in checks.values():
            row["report_file"] = "../elsewhere"
    assert not evaluate(data, now=NOW, report_dir=tmp_path)["ready"]


def test_missing_and_oversized_fail(tmp_path):
    data = evidence(b"x")
    assert not evaluate(data, now=NOW, report_dir=tmp_path)["ready"]
    (tmp_path / "proof.json").write_bytes(b"x" * (8 * 1024 * 1024 + 1))
    assert not evaluate(data, now=NOW, report_dir=tmp_path)["ready"]
