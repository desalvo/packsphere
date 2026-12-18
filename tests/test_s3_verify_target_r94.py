import pytest
from packsphere.s3_recovery import export_s3, restore_s3, verify_target_s3, RecoveryError
from test_s3_recovery_r91 import Client, RestoreClient, key


def test_strict_complete_and_extra_object(tmp_path):
    data = b"correct"
    source = Client({key(data): data})
    root = tmp_path / "snapshot"
    export_s3(source, "src", root)
    dest = RestoreClient({})
    assert verify_target_s3(dest, "dst", root, strict=True)["complete"] is False
    restore_s3(dest, "dst", root)
    assert verify_target_s3(dest, "dst", root, strict=True) == {
        "verified": 1,
        "missing": 0,
        "complete": True,
        "unexpected": 0,
    }
    dest.objects[key(b"extra")] = b"extra"
    report = verify_target_s3(dest, "dst", root, strict=True)
    assert report["unexpected"] == 1 and not report["complete"]
    assert verify_target_s3(dest, "dst", root, strict=False)["complete"]


def test_strict_reject_invalid_inventory(tmp_path):
    data = b"correct"
    src = Client({key(data): data})
    root = tmp_path / "snapshot"
    export_s3(src, "src", root)

    class Duplicate(RestoreClient):
        def list_objects_v2(self, **kwargs):
            return {
                "Contents": [{"Key": key(data), "Size": len(data)}, {"Key": key(data), "Size": len(data)}],
                "IsTruncated": False,
            }

    with pytest.raises(RecoveryError):
        verify_target_s3(Duplicate({key(data): data}), "dst", root, strict=True)


def test_strict_reject_cycling_pagination(tmp_path):
    data = b"correct"
    src = Client({key(data): data})
    root = tmp_path / "snapshot"
    export_s3(src, "src", root)

    class Cycling(RestoreClient):
        def list_objects_v2(self, **kwargs):
            return {"Contents": [], "IsTruncated": True, "NextContinuationToken": "loop"}

    with pytest.raises(RecoveryError):
        verify_target_s3(Cycling({key(data): data}), "dst", root, strict=True)
