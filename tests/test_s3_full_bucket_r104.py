"""Full namespace S3 recovery is opt-in and preserves legacy exports."""

import hashlib
import json
import pytest
from packsphere.s3_recovery import (
    export_s3,
    verify_export,
    verify_source_s3,
    verify_target_s3,
    restore_s3,
    RecoveryError,
    FULL_FORMAT,
    LEGACY_FORMAT,
)
from test_s3_recovery_r91 import Client, RestoreClient, key


def test_full_bucket_roundtrip(tmp_path):
    objects = {
        "oci/blobs/example": b"oci-content",
        "repositories/main/repodata/repomd.xml": b"<xml/>",
        key(b"original"): b"original",
    }
    root = tmp_path / "snapshot"
    inventory = export_s3(Client(objects), "source", root, all_namespaces=True, verify_source_after=True)
    assert inventory["format"] == FULL_FORMAT
    assert verify_export(root)["objects"] == 3
    dest = RestoreClient({})
    assert restore_s3(dest, "target", root)["objects"] == 3
    assert dest.objects == objects
    assert verify_target_s3(dest, "target", root, strict=True)["complete"]
    assert verify_source_s3(dest, "target", root)["complete"]


def test_default_still_rejects_non_tenant(tmp_path):
    with pytest.raises(RecoveryError):
        export_s3(Client({"oci/a": b"data"}), "b", tmp_path / "out")


@pytest.mark.parametrize(
    "path", ["../escape", "oci//x", "/absolute", "oci/./x", "oci/../x", "MANIFEST.json", ".INCOMPLETE", "oci\\other"]
)
def test_invalid_full_bucket_key(tmp_path, path):
    with pytest.raises(RecoveryError):
        export_s3(
            Client({path: b"data"}),
            "b",
            tmp_path / ("dest-" + hashlib.sha256(path.encode()).hexdigest()[:8]),
            all_namespaces=True,
        )


def test_full_bucket_detects_tampering(tmp_path):
    root = tmp_path / "out"
    export_s3(Client({"oci/manifest": b"good"}), "b", root, all_namespaces=True)
    (root / "oci/manifest").write_bytes(b"bad!")
    with pytest.raises(RecoveryError):
        verify_export(root)


def test_legacy_format_still_valid(tmp_path):
    root = tmp_path / "out"
    content = b"abc"
    assert export_s3(Client({key(content): content}), "b", root)["format"] == LEGACY_FORMAT
    assert verify_export(root)["objects"] == 1


def test_reject_file_directory_collision(tmp_path):
    with pytest.raises(RecoveryError):
        export_s3(Client({"oci/a": b"file", "oci/a/child": b"child"}), "bucket", tmp_path / "bad", all_namespaces=True)
