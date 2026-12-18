import hashlib
import json
import sqlite3
import pytest
from packsphere import recovery_set
from packsphere.offline_bundle import create as make_bundle


def setup(tmp_path):
    db = tmp_path / "db.sqlite3"
    sqlite3.connect(db).close()
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "test").write_text("hello")
    bundle = tmp_path / "bundle.tar"
    make_bundle(db, artifacts, bundle, quiesced=True)
    export = tmp_path / "s3"
    export.mkdir()
    data = b"testblob"
    sha = hashlib.sha256(data).hexdigest()
    key = f"tenants/1/blobs/sha256/{sha[:2]}/{sha}"
    p = export / key
    p.parent.mkdir(parents=True)
    p.write_bytes(data)
    (export / "MANIFEST.json").write_text(
        json.dumps(
            {
                "format": "packsphere-s3-tenant-blobs-v1",
                "objects": [{"key": key, "sha256": sha, "size": len(data)}],
                "total_bytes": len(data),
            }
        )
    )
    return bundle, export, p


def test_round_trip(tmp_path):
    bundle, export, _ = setup(tmp_path)
    target = tmp_path / "attestation.json"
    recovery_set.create(bundle, export, target, writers_stopped=True)
    assert recovery_set.verify(target, bundle, export)["verified"]
    assert target.stat().st_mode & 0o077 == 0


def test_requires_quiesce_and_no_overwrite(tmp_path):
    bundle, export, _ = setup(tmp_path)
    target = tmp_path / "a.json"
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.create(bundle, export, target)
    recovery_set.create(bundle, export, target, writers_stopped=True)
    with pytest.raises(FileExistsError):
        recovery_set.create(bundle, export, target, writers_stopped=True)


def test_corrupt_s3_detected(tmp_path):
    bundle, export, blob = setup(tmp_path)
    target = tmp_path / "a.json"
    recovery_set.create(bundle, export, target, writers_stopped=True)
    blob.write_bytes(b"corrupt")
    with pytest.raises(Exception):
        recovery_set.verify(target, bundle, export)


def test_corrupt_attestation_detected(tmp_path):
    bundle, export, _ = setup(tmp_path)
    target = tmp_path / "a.json"
    recovery_set.create(bundle, export, target, writers_stopped=True)
    obj = json.loads(target.read_text())
    obj["bundle"]["sha256"] = "0" * 64
    target.write_text(json.dumps(obj))
    with pytest.raises(recovery_set.RecoverySetError):
        recovery_set.verify(target, bundle, export)
