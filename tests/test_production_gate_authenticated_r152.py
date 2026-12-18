import hashlib
from datetime import datetime, timezone
import pytest
from packsphere.production_gates import (
    REQUIRED,
    ProductionGateError,
    authenticate_evidence,
    verify_evidence_authentication,
    main,
)

KEY = b"signing-secret-with-at-least-32-bytes-123456789"
NOW = datetime.now(timezone.utc)


def sample():
    row = {
        "passed": True,
        "verifier": "test",
        "run_id": "test-run",
        "verified_at": NOW.isoformat(),
        "sha256": hashlib.sha256(b"proof").hexdigest(),
    }
    return {domain: {name: dict(row) for name in names} for domain, names in REQUIRED.items()}


def test_signed_evidence_roundtrip():
    signed = authenticate_evidence(sample(), KEY)
    verify_evidence_authentication(signed, KEY)


def test_claim_change_rejected():
    signed = authenticate_evidence(sample(), KEY)
    signed["repository_security"]["signed_only"]["passed"] = False
    with pytest.raises(ProductionGateError):
        verify_evidence_authentication(signed, KEY)


def test_report_reference_change_rejected():
    signed = authenticate_evidence(sample(), KEY)
    signed["repository_security"]["signed_only"]["report_file"] = "different.json"
    with pytest.raises(ProductionGateError):
        verify_evidence_authentication(signed, KEY)


def test_missing_or_wrong_key_rejected():
    with pytest.raises(ProductionGateError):
        verify_evidence_authentication(sample(), KEY)
    with pytest.raises(ProductionGateError):
        verify_evidence_authentication(authenticate_evidence(sample(), KEY), b"x" * 32)


def test_short_key_rejected():
    with pytest.raises(ProductionGateError):
        authenticate_evidence(sample(), b"short")


def test_cli_authentication_and_key_permissions(tmp_path):
    import json

    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps(authenticate_evidence(sample(), KEY)))
    key = tmp_path / "key"
    key.write_bytes(KEY)
    key.chmod(0o600)
    assert main([str(evidence), "--authentication-key-file", str(key)]) == 0
    key.chmod(0o644)
    assert main([str(evidence), "--authentication-key-file", str(key)]) == 2


def test_cli_rejects_tampered_evidence(tmp_path):
    import json

    content = authenticate_evidence(sample(), KEY)
    content["ha_billing"]["payment_provider"]["passed"] = False
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(content))
    key = tmp_path / "key"
    key.write_bytes(KEY)
    key.chmod(0o600)
    assert main([str(path), "--authentication-key-file", str(key)]) == 2
