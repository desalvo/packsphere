import hashlib
from pathlib import Path
import pytest
from packsphere.s3_recovery import export_s3, verify_export, restore_s3, RecoveryError


class Client:
    def __init__(self, objects):
        self.objects = objects

    def list_objects_v2(self, **kwargs):
        return {"Contents": [{"Key": k, "Size": len(v)} for k, v in self.objects.items()], "IsTruncated": False}

    def download_fileobj(self, bucket, key, fp):
        fp.write(self.objects[key])


def key(payload):
    digest = hashlib.sha256(payload).hexdigest()
    return f"tenants/1/blobs/sha256/{digest[:2]}/{digest}"


def test_export_verify(tmp_path):
    payload = b"some content"
    root = tmp_path / "new"
    result = export_s3(Client({key(payload): payload}), "bucket", root)
    assert len(result["objects"]) == 1
    assert verify_export(root) == {"objects": 1, "total_bytes": len(payload)}


def test_reject_corruption(tmp_path):
    payload = b"good"
    root = tmp_path / "new"
    export_s3(Client({key(payload): payload}), "bucket", root)
    (root / key(payload)).write_bytes(b"evil")
    with pytest.raises(RecoveryError):
        verify_export(root)


def test_bad_key(tmp_path):
    with pytest.raises(RecoveryError):
        export_s3(Client({"../evil": b"x"}), "bucket", tmp_path / "new")


def test_refuse_existing(tmp_path):
    root = tmp_path / "new"
    root.mkdir()
    (root / "keep").write_text("preserved")
    with pytest.raises(RecoveryError):
        export_s3(Client({}), "bucket", root)
    assert (root / "keep").read_text() == "preserved"


def test_mismatched_digest(tmp_path):
    with pytest.raises(RecoveryError):
        export_s3(Client({key(b"good"): b"evil"}), "bucket", tmp_path / "new")


def test_size_limit(tmp_path):
    with pytest.raises(RecoveryError):
        export_s3(Client({key(b"good"): b"good"}), "bucket", tmp_path / "new", max_bytes=2)


def test_extra_file(tmp_path):
    root = tmp_path / "new"
    export_s3(Client({}), "bucket", root)
    (root / "extra").write_text("x")
    with pytest.raises(RecoveryError):
        verify_export(root)


class Missing(Exception):
    response = {"Error": {"Code": "404"}}


class RestoreClient(Client):
    def head_object(self, **kwargs):
        if kwargs["Key"] in self.objects:
            return {"ContentLength": len(self.objects[kwargs["Key"]])}
        raise Missing()

    def put_object(self, *, Bucket, Key, Body, ContentLength, IfNoneMatch, Metadata):
        assert IfNoneMatch == "*"
        if Key in self.objects:
            raise RuntimeError("conditional write refused")
        self.objects[Key] = Body.read()


def test_restore_new_bucket(tmp_path):
    payload = b"restore-me"
    source = tmp_path / "source"
    export_s3(Client({key(payload): payload}), "original", source)
    target = RestoreClient({})
    assert restore_s3(target, "destination", source)["objects"] == 1
    assert target.objects[key(payload)] == payload


def test_restore_refuse_existing(tmp_path):
    payload = b"restore-me"
    source = tmp_path / "source"
    export_s3(Client({key(payload): payload}), "original", source)
    target = RestoreClient({key(payload): b"old"})
    with pytest.raises(RecoveryError):
        restore_s3(target, "destination", source)
    assert target.objects[key(payload)] == b"old"


def test_restore_failclosed_head_error(tmp_path):
    payload = b"restore-me"
    source = tmp_path / "source"
    export_s3(Client({key(payload): payload}), "original", source)

    class Unavailable(RestoreClient):
        def head_object(self, **kwargs):
            raise RuntimeError("service unavailable")

    target = Unavailable({})
    with pytest.raises(RecoveryError):
        restore_s3(target, "destination", source)
    assert not target.objects


def test_resume_exact_only(tmp_path):
    from packsphere.s3_recovery import verify_target_s3

    payload = b"resume"
    src = tmp_path / "src"
    export_s3(Client({key(payload): payload}), "a", src)
    target = RestoreClient({key(payload): payload})
    assert restore_s3(target, "b", src, resume=True)["reused"] == 1
    assert verify_target_s3(target, "b", src)["complete"]
    target.objects[key(payload)] = b"wrong"
    with pytest.raises(RecoveryError):
        restore_s3(target, "b", src, resume=True)


def test_verify_target_missing(tmp_path):
    from packsphere.s3_recovery import verify_target_s3

    payload = b"missing"
    src = tmp_path / "src"
    export_s3(Client({key(payload): payload}), "a", src)
    assert verify_target_s3(RestoreClient({}), "b", src) == {"verified": 0, "missing": 1, "complete": False}


def test_no_overwrite_on_concurrent_put(tmp_path):
    payload = b"collision"
    src = tmp_path / "src"
    export_s3(Client({key(payload): payload}), "a", src)

    class Racing(RestoreClient):
        def put_object(self, **kw):
            self.objects[kw["Key"]] = b"concurrent"
            raise RuntimeError("conditional write refused")

    target = Racing({})
    with pytest.raises(RuntimeError):
        restore_s3(target, "b", src)
    assert target.objects[key(payload)] == b"concurrent"
