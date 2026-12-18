"""Live database evidence must be independent of operator checkboxes."""

from unittest.mock import patch
import pytest
from packsphere import recovery_readiness, recovery_postgres


def test_live_postgres_required_fail_closed(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(
            recovery_readiness.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}
        ),
    ):
        with pytest.raises(ValueError, match="destination URL"):
            recovery_readiness.assess("a", "b", "c", root, postgres_verified=True, require_live_postgres=True)


def test_live_postgres_evidence_and_failure(tmp_path):
    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(
            recovery_readiness.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}
        ),
    ):
        with patch.object(recovery_readiness.recovery_postgres, "verify_destination", return_value={"primary": True}):
            report = recovery_readiness.assess(
                "a",
                "b",
                "c",
                root,
                postgres_url="postgresql://localhost/db",
                require_live_postgres=True,
                s3_verified=True,
                secrets_verified=True,
                writers_stopped=True,
                operator_approved=True,
            )
            assert report["ready_for_manual_activation"]
            assert report["postgres_verification_mode"] == "live-read-only"
            assert report["postgres_content_equivalence_verified"] is False
        with patch.object(
            recovery_readiness.recovery_postgres, "verify_destination", side_effect=ValueError("bad database")
        ):
            with pytest.raises(ValueError, match="bad database"):
                recovery_readiness.assess(
                    "a", "b", "c", root, postgres_url="postgresql://localhost/db", require_live_postgres=True
                )


def test_invalid_database_options():
    for url in ("sqlite:///wrong", "", None):
        with pytest.raises(ValueError, match="PostgreSQL destination"):
            recovery_postgres.verify_destination(url)
    with pytest.raises(ValueError, match="Invalid expected"):
        recovery_postgres.verify_destination("postgresql://host/db", expected_database="")
