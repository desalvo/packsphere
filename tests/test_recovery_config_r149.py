from unittest.mock import Mock, patch
import pytest
from packsphere import recovery_run


def test_requires_remote_and_attested_config(tmp_path):
    with pytest.raises(ValueError, match="requires a client"):
        recovery_run.stage("a", "b", "c", tmp_path / "out", apply_bucket_configuration=True)


def test_s3_configuration_preview_and_apply(tmp_path):
    dst = tmp_path / "out"
    mockclient = Mock()
    verified = {"s3_objects": 1, "bundle_sha256": "hash", "bucket_configuration": {"sha256": "trusted"}}
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value=verified),
        patch.object(recovery_run.recovery_set, "preflight", return_value={"destination_state": "empty"}),
        patch.object(
            recovery_run.offline_bundle,
            "restore",
            side_effect=lambda bundle, dest: (dest.mkdir(), {"database_imported": False})[1],
        ),
        patch.object(recovery_run, "_save_checkpoint"),
        patch.object(recovery_run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(recovery_run.s3_recovery, "restore_s3", return_value={"complete": True}),
        patch.object(
            recovery_run.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 1},
        ),
        patch.object(
            recovery_run.s3_bucket_configuration,
            "restore",
            side_effect=[{"dry_run": True, "would_apply": ["policy"]}, {"dry_run": False, "applied": ["policy"]}],
        ) as apply,
        patch.object(
            recovery_run.s3_bucket_configuration,
            "compare_remote",
            side_effect=[{"complete": False, "mismatches": ["policy"]}, {"complete": True, "mismatches": []}],
        ),
    ):
        result = recovery_run.stage(
            "attest",
            "bundle",
            "export",
            dst,
            client=mockclient,
            bucket="bucket",
            bucket_configuration="cfg",
            apply_bucket_configuration=True,
        )
    assert result["bucket_configuration_applied"] is True
    assert result["activation_required"] is True
    assert result["bucket_configuration_postcheck_required"] is False
    assert [c.kwargs["apply"] for c in apply.call_args_list] == [False, True]


def test_no_apply_without_opt_in(tmp_path):
    dst = tmp_path / "out"
    with (
        patch.object(recovery_run.recovery_set, "verify", return_value={"s3_objects": 0, "bundle_sha256": "hash"}),
        patch.object(recovery_run.recovery_set, "preflight", return_value={"destination_state": "empty"}),
        patch.object(recovery_run.offline_bundle, "restore", side_effect=lambda b, d: (d.mkdir(), {})[1]),
        patch.object(recovery_run, "_save_checkpoint"),
        patch.object(recovery_run, "_verify_checkpoint", return_value={"files": {}}),
        patch.object(recovery_run.s3_recovery, "restore_s3", return_value={}),
        patch.object(
            recovery_run.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 0},
        ),
        patch.object(recovery_run.s3_bucket_configuration, "restore", return_value={"dry_run": True}) as op,
    ):
        result = recovery_run.stage("a", "b", "c", dst, client=Mock(), bucket="bucket", bucket_configuration="cfg")
    assert result["bucket_configuration_applied"] is False
    op.assert_called_once()
    assert op.call_args.kwargs["apply"] is False
