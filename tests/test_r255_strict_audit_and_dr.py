"""Regression tests for broad transaction preflight and strict recovery gates."""

from unittest.mock import patch
import pytest
from packsphere.audit import requires_durable_preflight
from packsphere import recovery_readiness as r


def test_mutation_audit_matrix():
    cases = [
        ("POST", "/api/tenants/demo/artifacts", True),
        ("DELETE", "/api/tenants/demo/billing/receipts/4", True),
        ("PATCH", "/api/tenants/demo/settings", True),
        ("POST", "/api/admin/users", True),
        ("POST", "/api/me/profile", True),
        ("POST", "/api/login", False),
        ("GET", "/api/tenants/demo/artifacts", False),
        ("POST", "/api/unrelated", True),
    ]
    for method, path, expected in cases:
        assert requires_durable_preflight(method, path) is expected


def test_strict_recovery_rejects_unverified_remote(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(r.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
    ):
        with pytest.raises(ValueError, match="S3 client"):
            r.assess(
                "a",
                "b",
                "c",
                root,
                strict_activation=True,
                postgres_verified=True,
                s3_verified=True,
                operator_approved=True,
                writers_stopped=True,
                secrets_verified=True,
            )


def test_strict_recovery_requires_pg_content(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(r.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
        patch.object(
            r.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 0},
        ),
        patch.object(r.recovery_postgres, "verify_destination", return_value={"ok": True, "primary": True}),
    ):
        with pytest.raises(ValueError, match="content evidence"):
            r.assess(
                "a",
                "b",
                "c",
                root,
                strict_activation=True,
                s3_client=object(),
                s3_bucket="bucket",
                postgres_url="postgresql://dummy/db",
            )
