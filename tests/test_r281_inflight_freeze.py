"""The external fencing generation must survive each long-running capture operation."""

from pathlib import Path
from unittest.mock import patch

import pytest

from packsphere import coordinated_capture, offline_bundle, s3_bucket_configuration, s3_recovery
from test_s3_recovery_r91 import Client as S3Client
from test_s3_bucket_configuration_r112 import Client as ConfigClient


class FreezeLost(RuntimeError):
    pass


def test_s3_export_checks_freeze_between_streamed_chunks(tmp_path):
    class ChunkClient(S3Client):
        def download_fileobj(self, bucket, key, stream):
            stream.write(b"ab")
            stream.write(b"cd")

    calls = []

    def assert_freeze():
        calls.append(1)
        if len(calls) >= 4:
            raise FreezeLost("fence generation lost")

    destination = tmp_path / "s3"
    with pytest.raises(FreezeLost, match="fence generation lost"):
        s3_recovery.export_s3(
            ChunkClient({"oci/data": b"abcd"}), "bucket", destination, all_namespaces=True, assert_freeze=assert_freeze
        )
    assert len(calls) >= 4
    assert (destination / ".INCOMPLETE").exists()
    assert not (destination / s3_recovery.MANIFEST).exists()


def test_s3_source_reverification_checks_freeze_during_stream(tmp_path):
    client = S3Client({"oci/data": b"hello"})
    destination = tmp_path / "s3"
    s3_recovery.export_s3(client, "bucket", destination, all_namespaces=True)
    calls = []

    def assert_freeze():
        calls.append(1)
        if len(calls) >= 3:
            raise FreezeLost("freeze expired during verification")

    with pytest.raises(FreezeLost, match="freeze expired"):
        s3_recovery.verify_source_s3(client, "bucket", destination, assert_freeze=assert_freeze)
    assert len(calls) >= 3


def test_bucket_configuration_checks_fence_between_remote_reads(tmp_path):
    client = ConfigClient()
    calls = []

    def assert_freeze():
        calls.append(1)
        if len(calls) >= 2:
            raise FreezeLost("generation rotated")

    destination = tmp_path / "config"
    with pytest.raises(FreezeLost, match="generation rotated"):
        s3_bucket_configuration.capture(client, "bucket", destination, assert_freeze=assert_freeze)
    assert len(client.calls) == 1
    assert not destination.exists()


def test_offline_bundle_checks_fence_before_source_copy(tmp_path):
    db = tmp_path / "db.sqlite3"
    db.write_bytes(b"db")
    root = tmp_path / "artifacts"
    root.mkdir()
    (root / "data").write_bytes(b"contents")
    destination = tmp_path / "backup.bundle"
    calls = []

    def assert_freeze():
        calls.append(1)
        if len(calls) >= 2:
            raise FreezeLost("fence revoked")

    with pytest.raises(FreezeLost, match="fence revoked"):
        offline_bundle.create(db, root, destination, quiesced=True, assert_freeze=assert_freeze)
    assert not destination.exists()


def test_coordinator_passes_generation_assertion_to_each_backend(tmp_path):
    seen = []

    def bundle(db, artifacts, target, **kwargs):
        kwargs["assert_freeze"]()
        seen.append("bundle")
        Path(target).write_bytes(b"fake")

    def export(client, bucket, target, **kwargs):
        kwargs["assert_freeze"]()
        seen.append("s3")
        Path(target).mkdir()

    def config(client, bucket, target, **kwargs):
        kwargs["assert_freeze"]()
        seen.append("config")
        Path(target).write_bytes(b"fake")

    with (
        patch.object(coordinated_capture.offline_bundle, "create", side_effect=bundle),
        patch.object(coordinated_capture.s3_recovery, "export_s3", side_effect=export),
        patch.object(coordinated_capture.s3_bucket_configuration, "capture", side_effect=config),
        patch.object(
            coordinated_capture.recovery_set, "create", side_effect=lambda b, e, a, **kw: Path(a).write_text("{}")
        ),
        patch.object(coordinated_capture.recovery_set, "_verify_contents", return_value={"verified": True}),
    ):
        result = coordinated_capture.capture(
            "db",
            "files",
            object(),
            "bucket",
            tmp_path / "capture",
            freeze_assertion=lambda: "epoch-7",
            expected_freeze_token="epoch-7",
        )
    assert result["complete"] is True
    assert seen == ["bundle", "s3", "config"]
