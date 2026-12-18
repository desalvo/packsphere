import pytest
from packsphere.s3_recovery import export_s3, RecoveryError, verify_export
from test_s3_recovery_r91 import Client, key


def test_export_optional_remote_readback(tmp_path):
    data = b"snapshot"
    client = Client({key(data): data})
    root = tmp_path / "export"
    result = export_s3(client, "src", root, verify_source_after=True)
    assert len(result["objects"]) == 1
    assert verify_export(root)["objects"] == 1


def test_export_detects_remote_mutation(tmp_path):
    data = b"snapshot"

    class Mutating(Client):
        def download_fileobj(self, bucket, name, fp):
            super().download_fileobj(bucket, name, fp)
            self.count = getattr(self, "count", 0) + 1
            if self.count == 1:
                self.objects[name] = b"bad contents"

    with pytest.raises(RecoveryError, match="differs|mismatch"):
        export_s3(Mutating({key(data): data}), "src", tmp_path / "export", verify_source_after=True)


def test_export_detects_cycle(tmp_path):
    data = b"snapshot"

    class Cycling(Client):
        def list_objects_v2(self, **kwargs):
            return {"Contents": [], "IsTruncated": True, "NextContinuationToken": "same"}

    with pytest.raises(RecoveryError, match="pagination"):
        export_s3(Cycling({key(data): data}), "src", tmp_path / "export")
