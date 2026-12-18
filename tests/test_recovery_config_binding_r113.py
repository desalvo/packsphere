import pytest
from packsphere import recovery_set, recovery_run
from packsphere.s3_bucket_configuration import capture
from test_recovery_set_r95 import setup
from test_s3_bucket_configuration_r112 import Client


def test_attested_config_cannot_be_omitted_or_swapped(tmp_path):
    bundle, export, _ = setup(tmp_path)
    conf = tmp_path / "config.json"
    capture(Client(), "bucket", conf)
    attest = tmp_path / "attestation.json"
    recovery_set.create(bundle, export, attest, writers_stopped=True, bucket_configuration=conf)
    assert (
        recovery_set.verify(attest, bundle, export, bucket_configuration=conf)["bucket_configuration"]["bucket"]
        == "bucket"
    )
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.verify(attest, bundle, export)
    other = tmp_path / "other.json"
    capture(Client(), "different", other)
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.verify(attest, bundle, export, bucket_configuration=other)
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.preflight(attest, bundle, export, object(), "wrong", bucket_configuration=conf)


def test_unattested_config_and_resume_tampering_rejected(tmp_path):
    bundle, export, _ = setup(tmp_path)
    conf = tmp_path / "config.json"
    capture(Client(), "bucket", conf)
    attest = tmp_path / "a.json"
    recovery_set.create(bundle, export, attest, writers_stopped=True)
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.verify(attest, bundle, export, bucket_configuration=conf)
    bound = tmp_path / "bound.json"
    recovery_set.create(bundle, export, bound, writers_stopped=True, bucket_configuration=conf)
    staged = tmp_path / "stage"
    result = recovery_run.stage(bound, bundle, export, staged, bucket_configuration=conf)
    assert result["activation_required"] and not result["bucket_configuration_applied"]
    assert result["bucket_configuration_verified"]
    conf.write_text(conf.read_text() + "\n")
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_run.stage(bound, bundle, export, staged, bucket_configuration=conf, resume=True)
