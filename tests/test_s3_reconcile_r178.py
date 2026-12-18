import pytest
from packsphere.s3_recovery import export_s3, restore_s3, reconcile_s3, RecoveryError
from test_s3_recovery_r91 import Client, RestoreClient, key


def test_complete_then_missing_and_extra(tmp_path):
    data = b"reconciliation"
    k = key(data)
    source = Client({k: data})
    target = RestoreClient({})
    root = tmp_path / "export"
    export_s3(source, "source", root)
    assert reconcile_s3(source, "source", target, "target", root)["complete"] is False
    restore_s3(target, "target", root)
    result = reconcile_s3(source, "source", target, "target", root)
    assert result["complete"] is True and result["source"]["verified"] == 1 and result["target"]["verified"] == 1
    target.objects[key(b"extra")] = b"extra"
    assert reconcile_s3(source, "source", target, "target", root)["target"]["unexpected"] == 1


def test_source_drift_fails_closed(tmp_path):
    data = b"original"
    k = key(data)
    source = Client({k: data})
    target = RestoreClient({})
    root = tmp_path / "export"
    export_s3(source, "source", root)
    restore_s3(target, "target", root)
    source.objects[k] = b"tampered"
    with pytest.raises(RecoveryError):
        reconcile_s3(source, "source", target, "target", root)


def test_same_remote_rejected(tmp_path):
    client = Client({})
    with pytest.raises(RecoveryError):
        reconcile_s3(client, "same", client, "same", tmp_path)
