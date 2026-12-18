from unittest.mock import Mock, patch
import pytest
from packsphere import recovery_run


def test_pg_urls_must_be_paired(tmp_path):
    with pytest.raises(ValueError, match="Both PostgreSQL"):
        recovery_run.stage("a", "b", "c", tmp_path / "fresh", postgres_destination="postgresql://host/target")


@patch.object(recovery_run.offline_bundle, "restore_postgres_bundle")
@patch.object(recovery_run.offline_bundle, "restore")
@patch.object(recovery_run.recovery_set, "verify")
def test_pg_import_is_selected(verify, restore, pgrestore, tmp_path):
    verify.return_value = {"s3_objects": 1, "bundle_sha256": "mock"}
    pgrestore.return_value = {"database_imported": True, "database_dump": "db.dump"}
    pgrestore.side_effect = lambda bundle, dst, *args, **kwargs: (
        dst.mkdir(),
        {"database_imported": True, "database_dump": "db.dump"},
    )[1]
    out = recovery_run.stage(
        "a",
        "b",
        "c",
        tmp_path / "fresh",
        postgres_destination="postgresql://target/target",
        postgres_source="postgresql://source/source",
    )
    assert out["database_imported"] is True and out["activation_required"] is True
    restore.assert_not_called()
    pgrestore.assert_called_once()


@patch.object(recovery_run.offline_bundle, "restore_postgres_bundle")
@patch.object(recovery_run.recovery_set, "preflight")
@patch.object(recovery_run.recovery_set, "verify")
def test_preflight_rejects_partial_before_pg_import(verify, preflight, pgrestore, tmp_path):
    verify.return_value = {"s3_objects": 1, "bundle_sha256": "mock"}
    preflight.return_value = {"destination_state": "partial"}
    with pytest.raises(ValueError, match="resume"):
        recovery_run.stage(
            "a",
            "b",
            "c",
            tmp_path / "fresh",
            client=Mock(),
            bucket="bucket",
            postgres_source="postgresql://source/db",
            postgres_destination="postgresql://target/db",
        )
    pgrestore.assert_not_called()
