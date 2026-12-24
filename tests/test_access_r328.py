import hashlib
import socket
import threading

import paramiko as ssh
import pytest
from packsphere.config import Settings
from packsphere.db import make_engine, session_factory
from packsphere.sftp_gateway import serve
from packsphere.storage import make_store
from ephemeral_credentials import fresh_password
from test_core import auth

USER = {"username": "alex", "password": fresh_password()}
MEMBERS = "/api/tenants/default/members"
TOKENS = "/api/me/dav-tokens"


def login(client):
    return {"Authorization": "Bearer " + client.post("/api/login", json=USER).json()["access_token"]}


def person(client, admin):
    uid = client.post("/api/users", headers=admin, json=USER).json()["id"]
    assert client.post(MEMBERS, headers=admin, json={"username": "alex", "role": "publisher"}).status_code == 201
    return uid, login(client)


def test_revocation_across_protocols(client):
    admin = auth(client)
    uid, h = person(client, admin)
    upload = client.post(
        "/api/tenants/default/credentials", headers=h, json={"label": "CI", "scope": "publish", "lifetime_minutes": 5}
    ).json()["token"]
    dav = client.post(TOKENS, headers=h, json={}).json()["token"]
    scope = "repository:default/project:pull,push"
    token = client.get("/auth/token", auth=("alex", USER["password"]), params={"scope": scope}).json()["token"]
    assert client.patch(f"{MEMBERS}/{uid}", headers=admin, json={"role": "reader"}).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.request("PROPFIND", "/dav", headers={"Authorization": "Bearer " + dav}).status_code == 401
    assert (
        client.post("/v2/default/project/blobs/uploads/", headers={"Authorization": "Bearer " + token}).status_code
        == 401
    )
    assert (
        client.post(
            "/api/ci/default/artifacts/x", headers={"Authorization": "Bearer " + upload}, files={"file": ("x", b"x")}
        ).status_code
        == 401
    )
    reader = login(client)
    assert client.patch(f"{MEMBERS}/{uid}", headers=reader, json={"role": "owner"}).status_code == 403
    assert client.delete(f"{MEMBERS}/{uid}", headers=admin).status_code == 200
    assert client.get(MEMBERS, headers=login(client)).status_code == 403


def test_last_owner_tombstone_and_logout(client):
    admin = auth(client)
    uid, h = person(client, admin)
    account = f"/api/admin/users/{uid}"
    assert client.post("/api/tenants", headers=h, json={"slug": "private"}).status_code == 201
    assert client.delete(account, headers=admin).status_code == 409
    assert client.patch(account, headers=admin, json={"active": False}).status_code == 409
    assert client.delete(f"{MEMBERS}/1", headers=admin).status_code == 409
    assert (
        client.post("/api/tenants/private/members", headers=h, json={"username": "admin", "role": "owner"}).status_code
        == 201
    )
    assert client.patch(account, headers=admin, json={"active": False}).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.post("/api/login", json=USER).status_code == 401
    assert client.patch(account, headers=admin, json={"active": True}).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    h = login(client)
    assert client.post(account + "/revoke-sessions", headers=admin).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.delete(account, headers=admin).status_code == 200
    assert client.patch(account, headers=admin, json={"active": True}).status_code == 410
    assert client.post("/api/login", json=USER).status_code == 401
    assert client.delete("/api/admin/users/1", headers=admin).status_code == 409
    assert client.post("/api/me/logout", headers=admin).status_code == 200
    assert client.get("/api/me", headers=admin).status_code == 401


def test_quota_and_oci_mount(client, tmp_path):
    admin = auth(client)
    path = "/api/tenants/default/quota"
    for size in (0, 10, None):
        assert client.patch(path, headers=admin, json={"quota_bytes": size}).json()["quota_bytes"] == size
    for size in (-1, True, 2**63):
        assert client.patch(path, headers=admin, json={"quota_bytes": size}).status_code == 422
    root = tmp_path / "storage" / "oci" / "1" / "project"
    digest = hashlib.sha256(b"layer").hexdigest()
    for name in ("blobs/sha256/" + digest, "tags/stable", "uploads/staged", ".secrets", "manifests/sha256/" + digest):
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"layer")
    (root / "tags" / "bad").symlink_to(root / ".secrets")
    token = client.post(TOKENS, headers=admin, json={"projects": ["project"]}).json()["token"]
    h = {"Authorization": "Bearer " + token}
    base = "/dav/default/oci/project/"
    assert client.get(base + "blobs/sha256/" + digest, headers=h).content == b"layer"
    assert client.head(base + "manifests/sha256/" + digest, headers=h).status_code == 200
    assert client.get(base + "tags/stable", headers={**h, "range": "bytes=1-2"}).content == b"ay"
    for name in ("tags/bad", "uploads/staged", ".secrets", "visibility", "manifests/sha256/incomplete"):
        assert client.get(base + name, headers=h).status_code == 404
    assert client.delete(base + "tags/stable", headers=h).status_code == 405
    listing = client.request("PROPFIND", base, headers=h)
    assert b"tags" in listing.content and b"uploads" not in listing.content


def test_real_sftp_readonly_and_live_revoke(client, tmp_path):
    admin = auth(client)
    assert (
        client.post("/api/tenants/default/artifacts/demo", headers=admin, files={"file": ("demo", b"data")}).status_code
        == 201
    )
    token = client.post(TOKENS, headers=admin, json={"protocol": "sftp", "tenants": ["default"]}).json()
    assert client.request("PROPFIND", "/dav", headers={"Authorization": "Bearer " + token["token"]}).status_code == 401
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}", storage_root=str(tmp_path / "storage"))
    engine = make_engine(settings)
    hostkey = ssh.RSAKey.generate(2048)
    stop = threading.Event()
    assert next(t for t in client.get(TOKENS, headers=admin).json() if t["id"] == token["id"])["protocol"] == "sftp"
    with socket.create_server(("127.0.0.1", 0)) as listener:
        worker = threading.Thread(
            target=serve,
            args=(listener, hostkey, session_factory(engine), make_store(settings), settings.storage_root, stop),
        )
        worker.start()
        try:
            with ssh.Transport(socket.create_connection(listener.getsockname(), timeout=8)) as transport:
                transport.connect(hostkey=hostkey, username="admin", password=token["token"])
                with ssh.SFTPClient.from_transport(transport) as sftp:
                    sftp.get_channel().settimeout(8)
                    assert sftp.listdir("/") == ["default"]
                    assert "demo" in sftp.listdir("/default/files")
                    with pytest.raises(OSError):
                        sftp.open("/default/files/demo", "w")
                    with pytest.raises(OSError):
                        sftp.remove("/default/files/demo")
                    with pytest.raises(OSError):
                        sftp.listdir("/other/files")
                    with sftp.open("/default/files/demo", "r", bufsize=0) as f:
                        assert f.read(2) == b"da"
                        assert client.delete(TOKENS + "/" + str(token["id"]), headers=admin).status_code == 200
                        with pytest.raises(OSError):
                            f.read(2)
        finally:
            stop.set()
            worker.join(timeout=3)
            engine.dispose()
