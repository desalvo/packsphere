"""Audit correlation and strict DR schema proof regression."""

import json
from unittest.mock import patch
import pytest
from packsphere.audit import preflight_resource
from packsphere import recovery_readiness as r


@pytest.mark.parametrize(
    "path,expected",
    [
        ("/api/tenants/private-tenant/users/alice@example.com", "/api/tenants/{slug}/<resource>"),
        ("/api/admin/users/private-token", "/api/admin/<resource>"),
        ("/api/new/password/secret", "/api/<resource>"),
    ],
)
def test_preflight_never_stores_raw_identifiers(path, expected):
    assert preflight_resource(path) == expected


@pytest.mark.parametrize(
    "proof",
    [
        {"evidence": {"format": "packsphere-unsupported"}, "hmac_sha256": "0" * 64},
        {"evidence": {"format": "packsphere-pg-content-v1"}, "hmac_sha256": "0" * 64},
    ],
)
def test_strict_activation_rejects_legacy_evidence_before_comparison(tmp_path, proof):
    stage = tmp_path / "stage"
    stage.mkdir()
    evidence = tmp_path / "evidence"
    evidence.write_text(json.dumps(proof))
    key = tmp_path / "key"
    key.write_bytes(b"k" * 32)
    key.chmod(0o600)
    with (
        patch.object(r.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
        patch.object(
            r.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 0},
        ),
        patch.object(r.recovery_postgres, "verify_destination", return_value={"primary": True}),
        patch.object(r.recovery_pg_evidence, "compare") as compare,
    ):
        with pytest.raises(ValueError, match="complete v3"):
            r.assess(
                "a",
                "b",
                "c",
                stage,
                strict_activation=True,
                s3_client=object(),
                s3_bucket="bucket",
                postgres_url="postgresql://dummy/db",
                postgres_content_evidence=evidence,
                postgres_content_key_file=key,
                hmac_key_file=key,
            )
        compare.assert_not_called()
