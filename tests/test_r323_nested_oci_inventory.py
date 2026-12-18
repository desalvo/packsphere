from packsphere.oci_storage_inventory import blob_bytes
from packsphere.storage_metering import storage_bytes
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, User, Tenant


def test_nested_repository_inventory_and_symlink_exclusion(tmp_path):
    root = tmp_path / "oci" / "1"
    digest = "a" * 64
    blob = root / "team" / "service" / "blobs" / "sha256" / digest
    blob.parent.mkdir(parents=True)
    blob.write_bytes(b"abcdef")
    other = root / "service" / "blobs" / "sha256" / ("b" * 64)
    other.parent.mkdir(parents=True)
    other.write_bytes(b"123")
    (root / "team" / "service" / "uploads").mkdir()
    (root / "team" / "service" / "uploads" / ("c" * 64)).write_bytes(b"x" * 100)
    assert blob_bytes(root) == 9
    (root / "alias").symlink_to(root / "team", target_is_directory=True)
    (other.parent / ("d" * 64)).symlink_to(blob)
    assert blob_bytes(root) == 9


def test_storage_meter_nested_repository(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = User(username="nested-oci", password_hash="x")
        db.add(user)
        db.flush()
        tenant = Tenant(slug="nested", owner_id=user.id)
        db.add(tenant)
        db.flush()
        blob = tmp_path / "oci" / str(tenant.id) / "team" / "project" / "blobs" / "sha256" / ("a" * 64)
        blob.parent.mkdir(parents=True)
        blob.write_bytes(b"12345")
        assert storage_bytes(db, tmp_path, tenant.id) == 5
