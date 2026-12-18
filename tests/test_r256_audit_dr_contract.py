from unittest.mock import patch
import pytest
from packsphere.audit import requires_durable_preflight
from packsphere import recovery_readiness as r


@pytest.mark.parametrize(
    "method,path,expected",
    [
        ("POST", "/api/new-feature", True),
        ("PATCH", "/api/config", True),
        ("DELETE", "/api/tenants/x", True),
        ("POST", "/api/login", False),
        ("POST", "/api/logout", False),
        ("GET", "/api/config", False),
    ],
)
def test_mutation_audit_coverage(method, path, expected):
    assert requires_durable_preflight(method, path) is expected


def test_recovery_rejects_nonprimary_postgres(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(r.recovery_set, "verify", return_value={"bundle_sha256": "a", "s3_objects": 0}),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
        patch.object(r.recovery_postgres, "verify_destination", return_value={"primary": False}),
    ):
        with pytest.raises(ValueError, match="not independently verified"):
            r.assess("a", "b", "c", root, postgres_url="postgresql://dummy/db")


def test_recovery_rejects_negative_comparison(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    key = tmp_path / "key"
    key.write_bytes(b"k" * 32)
    key.chmod(0o600)
    proof = tmp_path / "proof"
    proof.write_text("{}")
    with (
        patch.object(r.recovery_set, "verify", return_value={"bundle_sha256": "a", "s3_objects": 0}),
        patch.object(r.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
        patch.object(r.recovery_postgres, "verify_destination", return_value={"primary": True}),
        patch.object(r.recovery_pg_evidence, "compare", return_value={"content_equivalence_verified": False}),
    ):
        with pytest.raises(ValueError, match="did not confirm"):
            r.assess(
                "a",
                "b",
                "c",
                root,
                postgres_url="postgresql://dummy/db",
                postgres_content_evidence=proof,
                postgres_content_key_file=key,
            )
