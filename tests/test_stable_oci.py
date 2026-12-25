"""Exercise malformed local inventories, safe recovery and registry error codes."""

import hashlib
import json
from unittest.mock import MagicMock
from fastapi import HTTPException
import pytest
from packsphere import oci_lifecycle as life
from test_core import auth

DESCRIPTOR = dict(digest="sha256:" + "1" * 64, mediaType="application/json", size=1)


@pytest.mark.parametrize(
    "content",
    [
        b"{",
        {},
        dict(schemaVersion=2, mediaType="invalid"),
        dict(schemaVersion=2, manifests=[]),
        dict(schemaVersion=2, manifests=[DESCRIPTOR]),
        dict(schemaVersion=2, subject={}),
        dict(schemaVersion=2, layers=[]),
        dict(schemaVersion=2),
        dict(schemaVersion=2, config=DESCRIPTOR, layers=[]),
    ],
)
def test_bad_graph(tmp_path, content):
    folder = tmp_path / "manifests" / "sha256"
    folder.mkdir(parents=True)
    data = content if isinstance(content, bytes) else json.dumps(content).encode()
    (folder / hashlib.sha256(data).hexdigest()).write_bytes(data)
    with pytest.raises(HTTPException) as error:
        life.Inventory(tmp_path)
    assert error.value.status_code == 503


@pytest.mark.parametrize(
    "name,data",
    [
        ("tags/bad", b"x" * 129),
        ("tags/bad", b"\xff"),
        ("tags/bad", b"missing"),
        ("manifests/sha256/" + "a" * 64, b"bad"),
        ("blobs/sha256/bad", b"x"),
    ],
)
def test_bad_object(tmp_path, name, data):
    p = tmp_path / name
    p.parent.mkdir(parents=True)
    p.write_bytes(data)
    with pytest.raises(HTTPException) as exc:
        life.Inventory(tmp_path)
    assert exc.value.status_code == 503


def test_interrupted_deletion(tmp_path):
    factory = MagicMock()
    receipt = factory.return_value.__enter__.return_value.get
    tx = tmp_path / ".deleting" / ("a" * 32)
    tx.mkdir(parents=True)
    tags = tmp_path / "tags"
    tags.mkdir()
    (tx / "tag.latest").write_bytes(b"old")
    with pytest.raises(HTTPException):
        life.recover(tmp_path, 1, factory, apply=False)
    with pytest.raises(HTTPException):
        life.recover(tmp_path, 1, factory, apply=True)
    receipt.return_value = None
    (tags / "latest").write_bytes(b"new")
    with pytest.raises(HTTPException):
        life.recover(tmp_path, 1, factory, apply=True)
    assert (tags / "latest").read_bytes() == b"new"
    (tags / "latest").unlink()
    life.recover(tmp_path, 1, factory, apply=True)
    assert (tags / "latest").read_bytes() == b"old"


def test_registry_errors(client, tmp_path):
    h = auth(client)
    api = "/api/oci/default/lab"
    base = "/v2/default/lab/"
    for data, status in [(b"bad", 400), (b"{}", 422)]:
        assert client.put(api + "/visibility", content=data, headers=h).status_code == status
    admin = h
    token = client.post("/api/tenants/default/credentials", headers=h, json=dict(label="lab", scope="publish")).json()[
        "token"
    ]
    h = {"Authorization": "Bearer " + token}
    media = "application/vnd.oci.image.manifest.v1+json"
    upload = base + "manifests/latest"
    assert client.put(upload, content=b"a", headers=h).status_code == 415
    for content in [
        b"bad",
        b"{}",
        *[
            json.dumps(dict(schemaVersion=2, config=config, layers=[], mediaType=media)).encode()
            for config in [None, "invalid", dict(DESCRIPTOR, size=-1)]
        ],
    ]:
        r = client.put(upload, content=content, headers={**h, "Content-Type": media})
        assert r.status_code == 400, r.text
    for path, code in [("manifests/bad!", 404), ("referrers/bad", 400), ("blobs/sha256:" + "0" * 64, 404)]:
        assert client.get(base + path, headers=h).status_code == code
    session = client.post(base + "blobs/uploads/", headers=h)
    url = session.headers["location"]
    assert client.put(url, headers=h).status_code == 400
    assert client.patch(url, content=b"a", headers={**h, "Content-Type": "text/plain"}).status_code == 415
    assert client.patch(url, content=b"a", headers={**h, "Content-Length": "2"}).status_code == 400
    assert client.patch(url, content=b"x" * 11000, headers=h).status_code == 413
    root = tmp_path / "storage/oci/1/lab"
    tags = root / "tags"
    tags.mkdir(exist_ok=True, parents=True)
    manifests = root / "manifests/sha256"
    manifests.mkdir(exist_ok=True, parents=True)
    blobs = root / "blobs/sha256"
    blobs.mkdir(exist_ok=True, parents=True)
    (blobs / ("a" * 64)).write_bytes(b"bad")
    (blobs / ("b" * 64)).symlink_to(tmp_path / "missing")
    (tags / "link").symlink_to(tmp_path / "missing")
    (tags / "missing").write_text("sha256:" + "3" * 64)
    (tags / "invalid").write_text("oops")
    (tags / "mismatch").write_text("sha256:" + "4" * 64)
    (manifests / ("4" * 64)).write_text("bad")
    h = admin
    for route in ["", "/summary", "/tags", "/tags?after=invalid"]:
        r = client.get(api + "/integrity" + route, headers=h)
        assert r.status_code == 200, r.text
    for name, code in [("missing", 404), ("invalid", 503), ("mismatch", 503)]:
        assert client.get(base + "manifests/" + name, headers=h).status_code == code


def test_lifecycle_inventory_safety(tmp_path):
    from packsphere import oci
    from types import SimpleNamespace
    import os

    tenant = SimpleNamespace(id=1)
    assert not life.tenant_has_objects(tmp_path, 1)
    assert not oci.public_pull_allowed(tmp_path, None, "lab")
    assert not oci.public_pull_allowed(tmp_path, tenant, "lab")
    root = tmp_path / "oci/1/lab"
    for name in ("uploads/file.lock", ".grace/" + "a" * 64, "visibility.json"):
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("{}")
    assert not life.tenant_has_objects(tmp_path, 1)
    with pytest.raises(HTTPException):
        oci.public_pull_allowed(tmp_path, tenant, "lab")
    file.unlink()
    file.symlink_to(tmp_path / "missing")
    assert life.tenant_has_objects(tmp_path, 1)
    with pytest.raises(HTTPException):
        oci.public_pull_allowed(tmp_path, tenant, "lab")
    file.unlink()
    file.symlink_to(tmp_path)
    assert life.tenant_has_objects(tmp_path, 1)
    file.unlink()
    with pytest.raises(HTTPException):
        life.Inventory(root).candidates(-1)
    obj = root / "blob"
    with pytest.raises(HTTPException):
        life.PinnedBlob(obj)
    obj.write_bytes(b"pkg")
    assert life.tenant_has_objects(tmp_path, 1)
    blob = life.PinnedBlob(obj)
    with pytest.raises(ValueError):
        blob.open("wb")
    with pytest.raises(HTTPException):
        blob.verify("a" * 64)
    assert blob.stream.closed
    os.link(obj, root / "link")
    with pytest.raises(HTTPException):
        life.PinnedBlob(obj)
    (tmp_path / "oci/2").symlink_to(tmp_path)
    assert life.tenant_has_objects(tmp_path, 2)
