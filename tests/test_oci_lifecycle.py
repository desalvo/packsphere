"""Registry and UI lifecycle operations share authorization, journal and storage accounting."""

import hashlib
import json
import os
import uuid
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from packsphere import audit
from packsphere.db import OCIUploadOwner, StorageDelta, LedgerEvent, Tenant
from packsphere.storage_integration import sample_integrated
from test_core import auth

V2 = "/v2/pool/tools"
API = "/api/oci/pool/tools"
MEDIA = "application/vnd.oci.image.manifest.v1+json"
PAYLOAD = b"small OCI config"
DIGEST = "sha256:" + hashlib.sha256(PAYLOAD).hexdigest()


@pytest.fixture
def repo(client, tmp_path):
    return prepare_repo(client, tmp_path, create_engine(f"sqlite:///{tmp_path / 'test.db'}"))


def prepare_repo(client, tmp_path, engine):
    admin = auth(client)
    assert client.post("/api/tenants", headers=admin, json={"slug": "pool"}).status_code == 201
    token = client.post(
        "/api/tenants/pool/credentials",
        headers=admin,
        json={"scope": "publish", "label": "pub", "lifetime_minutes": 15},
    ).json()["token"]
    writer = {"Authorization": "Bearer " + token}
    db = sessionmaker(bind=engine)
    with db() as session:
        tid = session.scalar(select(Tenant.id).filter_by(slug="pool"))
    sample_integrated(db, tmp_path / "storage")
    folder = tmp_path / "storage" / "oci" / str(tid) / "tools"
    push(client, writer)
    return admin, writer, folder, db


def push(client, writer, repo=V2):
    r = client.post(repo + "/blobs/uploads/?digest=" + DIGEST, headers=writer, content=PAYLOAD)
    assert r.status_code == 201, r.text


def manifest(client, writer, tag, **extra):
    media = extra.pop("mediaType", MEDIA)
    content = {"schemaVersion": 2, "mediaType": media, **extra}
    if "manifests" not in content:
        content.update(
            config={"mediaType": "application/vnd.oci.image.config.v1+json", "digest": DIGEST, "size": len(PAYLOAD)},
            layers=[],
        )
    raw = json.dumps(content).encode()
    response = client.put(V2 + "/manifests/" + tag, content=raw, headers={**writer, "Content-Type": media})
    assert response.status_code == 201, response.text
    if "subject" in content:
        assert response.headers["oci-subject"] == content["subject"]["digest"]
    return {"mediaType": media, "size": len(raw), "digest": response.headers["docker-content-digest"]}


def test_tag_subject_index_and_gc(client, repo):
    exercise_tag_gc(client, repo)


def exercise_tag_gc(client, repo):
    admin, writer, folder, _ = repo
    config = folder / "blobs/sha256" / DIGEST[7:]
    os.utime(config, (1, 1))
    main = manifest(client, writer, "latest")
    signed = manifest(client, writer, "signed", subject=main, artifactType="example/signed")
    index = manifest(client, writer, "index", mediaType="application/vnd.oci.image.index.v1+json", manifests=[main])
    refs = V2 + "/referrers/" + main["digest"]
    r = client.get(refs + "?artifactType=example/signed", headers=writer)
    assert r.headers["oci-filters-applied"] == "artifactType"
    assert r.json()["manifests"] == [{**signed, "artifactType": "example/signed"}]
    assert client.get(refs + "?artifactType=example/missing", headers=writer).json()["manifests"] == []
    assert client.get(API + "/lifecycle", headers=admin).json()["blob_bytes"] == len(PAYLOAD)
    assert client.delete(V2 + "/manifests/latest").status_code == 401
    protected = client.delete(V2 + "/blobs/" + DIGEST, headers=writer)
    assert protected.status_code == 405
    assert protected.headers["allow"] == "GET, HEAD"
    assert protected.json()["errors"][0]["code"] == "UNSUPPORTED"
    assert client.get(V2 + "/blobs/" + DIGEST, headers=writer).content == PAYLOAD
    assert client.delete(API + "/manifests/latest", headers=admin).status_code == 202
    path = V2 + "/manifests/" + main["digest"]
    assert client.get(path, headers=writer).status_code == 200
    for tag, desc in [("signed", signed), ("index", index)]:
        assert client.delete(path, headers=writer).status_code == 405
        assert client.delete(API + "/manifests/" + main["digest"], headers=admin).status_code == 409
        assert client.get(path, headers=writer).status_code == 200
        assert client.delete(V2 + "/manifests/" + tag, headers=writer).status_code == 202
        assert client.delete(V2 + "/manifests/" + desc["digest"], headers=writer).status_code == 202
    assert client.post(API + "/gc", headers=admin).json()["eligible_blobs"] == 0
    assert client.delete(path, headers=writer).status_code == 202
    assert client.post(API + "/gc", headers=admin).json()["eligible_blobs"] == 0
    os.utime(folder / ".grace" / DIGEST[7:], (1, 1))
    assert client.post(API + "/gc", headers=admin).json()["eligible_blobs"] == 1
    assert config.exists()
    assert client.delete(V2 + "/blobs/" + DIGEST, headers=writer).status_code == 202
    assert not config.exists()


def test_catalog_gc_republication_and_rollback(client, repo, monkeypatch):
    admin, writer, folder, db = repo
    assert client.get("/v2/_catalog").status_code == 401
    assert client.get("/api/oci/pool/repositories", headers=admin).json() == {"repositories": ["tools"]}
    path = folder / "blobs/sha256" / DIGEST[7:]
    os.utime(path, (1, 1))
    apply = API + "/gc?dry_run=false&grace_seconds=60"
    assert client.post(apply).status_code == 401
    assert client.post(API + "/gc?grace_seconds=0", headers=admin).status_code == 422
    assert client.post(API + "/gc", headers=admin).json()["eligible_bytes"] == len(PAYLOAD)

    def interrupted(*a, **kw):
        raise RuntimeError("interrupted")

    with monkeypatch.context() as m:
        m.setattr(audit, "append_in_business_transaction", interrupted)
        with pytest.raises(RuntimeError, match="interrupted"):
            client.post(apply, headers=admin)
    assert path.read_bytes() == PAYLOAD
    with db() as session:
        assert session.scalar(select(OCIUploadOwner)) is not None
    assert client.post(apply, headers=admin).json()["deleted_bytes"] == len(PAYLOAD)
    assert client.post(apply, headers=admin).json()["deleted_bytes"] == 0
    with db() as session:
        assert session.scalar(select(OCIUploadOwner)) is None
    push(client, writer)
    push(client, writer)
    with db() as session:
        assert sorted(session.scalars(select(StorageDelta.byte_count))) == [-len(PAYLOAD), len(PAYLOAD), len(PAYLOAD)]
        assert list(session.scalars(select(LedgerEvent.quantity).filter_by(kind="upload_bytes"))) == [len(PAYLOAD)] * 2
    push(client, writer, "/v2/pool/other")
    page = client.get("/v2/_catalog?n=1", headers=writer)
    assert page.json() == {"repositories": ["pool/other"]}
    assert client.get(page.links["next"]["url"], headers=writer).json() == {"repositories": ["pool/tools"]}


def test_interrupted_staging_and_unsafe_graph(client, repo):
    admin, writer, folder, _ = repo
    txn = folder / ".deleting" / uuid.uuid4().hex
    txn.mkdir(parents=True)
    path = folder / "blobs/sha256" / DIGEST[7:]
    path.rename(txn / ("blob." + DIGEST[7:]))
    assert client.post(API + "/gc", headers=admin).status_code == 409
    assert client.post(API + "/gc?dry_run=false", headers=admin).json()["deleted_bytes"] == 0
    assert path.read_bytes() == PAYLOAD
    digest = manifest(client, writer, "stable")["digest"]
    file = folder / "manifests/sha256" / digest[7:]
    file.write_bytes(b"{}")
    assert client.post(API + "/gc?dry_run=false", headers=admin).status_code == 503
    file.unlink()
    file.symlink_to(path)
    assert client.post(API + "/gc?dry_run=false", headers=admin).status_code == 503
    assert path.exists()


def test_repeated_push_renews_retention_and_active_reader_survives_gc(client, repo):
    from packsphere.oci_lifecycle import PinnedBlob

    admin, writer, folder, _ = repo
    path = folder / "blobs/sha256" / DIGEST[7:]
    os.utime(path, (1, 1))
    push(client, writer)
    assert client.post(API + "/gc", headers=admin).json()["eligible_blobs"] == 0
    pinned = PinnedBlob(path)
    try:
        pinned.verify(DIGEST[7:])
        os.utime(folder / ".grace" / DIGEST[7:], (1, 1))
        assert client.post(API + "/gc?dry_run=false", headers=admin).json()["deleted_blobs"] == 1
        assert not path.exists()
        stream = pinned.open("rb")
        stream.seek(0)
        assert stream.read() == PAYLOAD
    finally:
        pinned.stream.close()


def test_gc_rechecks_authorization_after_planning(tmp_path):
    """Changes between route admission and the deletion transaction must win."""
    from datetime import datetime, timezone
    from fastapi import HTTPException
    from packsphere.db import Base, Membership, RetiredTenant, User
    from packsphere.oci_lifecycle import Inventory, retire

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)
    with db.begin() as session:
        session.add(User(id=1, username="publisher", password_hash="disabled"))
        session.add(Tenant(id=1, slug="pool", owner_id=1))
        session.add(Membership(id=1, tenant_id=1, user_id=1, role="publisher"))
    folder = tmp_path / "tools"
    path = folder / "blobs/sha256" / DIGEST[7:]
    path.parent.mkdir(parents=True)
    path.write_bytes(PAYLOAD)
    os.utime(path, (1, 1))
    graph = Inventory(folder)
    assert graph.candidates(86400) == {DIGEST: len(PAYLOAD)}
    with db.begin() as session:
        session.get(Membership, 1).role = "reader"
    with pytest.raises(HTTPException) as error:
        retire(db, 1, 1, graph, "blob", [DIGEST[7:]])
    assert error.value.status_code == 403
    with db.begin() as session:
        session.get(Membership, 1).role = "publisher"
        session.add(RetiredTenant(tenant_id=1, actor_id=1, retired_at=datetime.now(timezone.utc)))
    with pytest.raises(HTTPException) as error:
        retire(db, 1, 1, graph, "blob", [DIGEST[7:]])
    assert error.value.status_code == 404
    assert path.read_bytes() == PAYLOAD


def test_referrer_can_precede_and_outlive_its_subject(client, repo):
    admin, writer, _, _ = repo
    config = {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": DIGEST, "size": len(PAYLOAD)}
    raw = json.dumps({"schemaVersion": 2, "mediaType": MEDIA, "config": config, "layers": []}).encode()
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    subject = {"mediaType": MEDIA, "size": len(raw), "digest": digest}
    ref = manifest(client, writer, "signed", subject=subject, artifactType="")
    target = V2 + "/manifests/" + digest
    refs = V2 + "/referrers/" + digest
    assert client.get(target, headers=writer).status_code == 404
    assert client.get(refs, headers=writer).json()["manifests"] == [{**ref, "artifactType": config["mediaType"]}]
    assert client.put(target, content=raw, headers={**writer, "Content-Type": MEDIA}).status_code == 201
    assert client.delete(target, headers=writer).status_code == 202
    assert client.get(refs, headers=writer).json()["manifests"][0]["digest"] == ref["digest"]
    assert client.post(API + "/gc", headers=admin).json()["eligible_blobs"] == 0


def test_registry_errors_keep_api_detail_and_subject_validation(client, repo):
    _, writer, _, _ = repo
    invalid = client.get(V2 + "/manifests/sha256:wrong", headers=writer)
    assert invalid.status_code == 400
    assert invalid.json()["errors"] == [{"code": "DIGEST_INVALID", "message": invalid.json()["detail"]}]
    item = manifest(client, writer, "present")
    for subject in [{**item, "size": -1}, {**item, "size": 0}, {**item, "digest": "broken"}]:
        config = {"mediaType": "application/json", "digest": DIGEST, "size": len(PAYLOAD)}
        result = client.put(
            V2 + "/manifests/invalid",
            json={"schemaVersion": 2, "mediaType": MEDIA, "config": config, "layers": [], "subject": subject},
            headers={**writer, "Content-Type": MEDIA},
        )
        assert result.status_code == 400
    assert client.get(V2 + "/manifests/invalid", headers=writer).json()["errors"][0]["code"] == "MANIFEST_UNKNOWN"


def test_upload_status_challenges_for_publisher_scope(client, repo):
    _, writer, _, _ = repo
    url = client.post(V2 + "/blobs/uploads/", headers=writer).headers["Location"]
    for method in (client.get, client.head):
        assert method(V2 + "/manifests/.unknown", headers=writer).status_code == 404
        challenge = method(url)
        assert challenge.status_code == 401
        assert 'scope="repository:pool/tools:push,pull"' in challenge.headers["WWW-Authenticate"]
        assert method(url, headers=writer).status_code == 204
