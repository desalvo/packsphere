import hashlib
from datetime import datetime, timezone
import pytest
from packsphere.production_gates import evaluate, REQUIRED, ProductionGateError
from packsphere.signing_policy import configured_signing_policy, SigningPolicyError

NOW = datetime(2026, 10, 15, tzinfo=timezone.utc)


def _evidence(raw):
    row = {
        "passed": True,
        "verifier": "external",
        "run_id": "test-1",
        "verified_at": NOW.isoformat(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "report_file": "report.json",
    }
    return {d: {key: dict(row) for key in checks} for d, checks in REQUIRED.items()}


def test_strict_requires_actual_report(tmp_path):
    with pytest.raises(ProductionGateError, match="requires report_dir"):
        evaluate(_evidence(b"good"), now=NOW, require_reports=True)
    (tmp_path / "report.json").write_bytes(b"good")
    assert evaluate(_evidence(b"good"), now=NOW, report_dir=tmp_path, require_reports=True)["ready"]


def test_strict_rejects_modified_report(tmp_path):
    (tmp_path / "report.json").write_bytes(b"bad")
    assert not evaluate(_evidence(b"good"), now=NOW, report_dir=tmp_path, require_reports=True)["ready"]


def test_case_variant_duplicate_signers_rejected(monkeypatch):
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", "a" * 40 + "," + "A" * 40)
    with pytest.raises(SigningPolicyError, match="duplicate"):
        configured_signing_policy()


def test_case_variant_duplicate_retired_rejected(monkeypatch):
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE", "b" * 40)
    monkeypatch.setenv("PACKSPHERE_REPOSITORY_SIGNERS_RETIRED", "a" * 40 + "," + "A" * 40)
    with pytest.raises(SigningPolicyError, match="Duplicate retired"):
        configured_signing_policy()
