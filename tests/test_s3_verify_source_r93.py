import pytest
from packsphere.s3_recovery import export_s3, verify_source_s3, RecoveryError
from test_s3_recovery_r91 import Client, key


def test_source_verification(tmp_path):
    payload = b"content"
    c = Client({key(payload): payload})
    dest = tmp_path / "export"
    export_s3(c, "b", dest)
    assert verify_source_s3(c, "b", dest) == {"verified": 1, "total_bytes": len(payload), "complete": True}


def test_source_modified(tmp_path):
    payload = b"content"
    c = Client({key(payload): payload})
    dest = tmp_path / "export"
    export_s3(c, "b", dest)
    c.objects[key(payload)] = b"changed"
    with pytest.raises(RecoveryError):
        verify_source_s3(c, "b", dest)


def test_source_added_or_removed(tmp_path):
    payload = b"content"
    c = Client({key(payload): payload})
    dest = tmp_path / "export"
    export_s3(c, "b", dest)
    c.objects[key(b"extra")] = b"extra"
    with pytest.raises(RecoveryError):
        verify_source_s3(c, "b", dest)
    c.objects.clear()
    with pytest.raises(RecoveryError):
        verify_source_s3(c, "b", dest)


def test_source_reject_repeated_pagination_token(tmp_path):
    c = Client({})
    dest = tmp_path / "export"
    export_s3(c, "b", dest)

    class Cycling(Client):
        def list_objects_v2(self, **kwargs):
            return {"Contents": [], "IsTruncated": True, "NextContinuationToken": "same"}

    with pytest.raises(RecoveryError):
        verify_source_s3(Cycling({}), "b", dest)
