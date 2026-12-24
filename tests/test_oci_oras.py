"""Opt-in registry clients against an isolated HTTPS PackSphere instance."""

import os
import secrets
import ssl
import shutil
import socket
import subprocess
import threading
import time

import httpx
import pytest
import uvicorn

from ephemeral_credentials import TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from test_core import auth
from test_oci_tls_transfer import local_tls


@pytest.fixture
def private_registry(tmp_path, monkeypatch):
    local_tls(tmp_path, monkeypatch)
    ca = tmp_path / "cert.pem"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        registry = f"127.0.0.1:{sock.getsockname()[1]}"
        base = "https://" + registry
        settings = Settings(
            database_url=f"sqlite:///{tmp_path / 'db'}",
            storage_root=str(tmp_path / "storage"),
            jwt_secret=secrets.token_urlsafe(48),
            bootstrap_user="admin",
            bootstrap_password=TEST_PASSWORD,
            public_base_url=base,
        )
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(settings),
                log_level="warning",
                ssl_certfile=str(ca),
                ssl_keyfile=str(tmp_path / "private.pem"),
            )
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            until = time.monotonic() + 30
            while thread.is_alive() and not server.started and time.monotonic() < until:
                time.sleep(0.05)
            assert server.started

            with httpx.Client(
                base_url=base, trust_env=False, timeout=30, verify=ssl.create_default_context(cafile=str(ca))
            ) as client:
                admin = auth(client)
                assert client.post("/api/tenants", headers=admin, json={"slug": "demo"}).status_code == 201
                assert (
                    client.put(
                        "/api/oci/demo/tools/visibility", headers=admin, json={"visibility": "private"}
                    ).status_code
                    == 200
                )
                challenge = client.get("/v2/demo/tools/tags/list", headers={"Host": "untrusted.invalid"})
                assert challenge.status_code == 401
                assert (
                    challenge.headers["WWW-Authenticate"]
                    == f'Bearer realm="{base}/auth/token",service="packsphere",scope="repository:demo/tools:pull"'
                )
                yield registry, ca, client
        finally:
            server.should_exit = True
            thread.join(10)


@pytest.mark.skipif(not os.environ.get("PACKSPHERE_TEST_ORAS"), reason="Set PACKSPHERE_TEST_ORAS to opt in")
def test_real_oras_push_and_pull(tmp_path, private_registry):
    registry, ca, _ = private_registry
    oras = shutil.which(os.environ["PACKSPHERE_TEST_ORAS"])
    assert oras is not None
    source = tmp_path / "fixture.txt"
    source.write_bytes(b"PackSphere local ORAS test")
    target = registry + "/demo/tools:release"

    def invoke(*args):
        result = subprocess.run(  # noqa: S603 - opt-in local ORAS executable, fixed test arguments
            [oras, *args, "--ca-file", str(ca), "--username", "admin", "--password-stdin"],
            input=TEST_PASSWORD + "\n",
            cwd=tmp_path,
            env={"HOME": str(tmp_path), "NO_PROXY": "127.0.0.1"},
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    invoke("push", target, "fixture.txt")
    assert "release" in invoke("repo", "tags", registry + "/demo/tools")
    invoke("pull", target, "--output", "fetched")
    assert (tmp_path / "fetched" / source.name).read_bytes() == source.read_bytes()


@pytest.mark.skipif(not os.environ.get("PACKSPHERE_TEST_CRANE"), reason="Set PACKSPHERE_TEST_CRANE to opt in")
def test_real_crane_image(tmp_path, private_registry):
    import json
    import tarfile
    import hashlib

    registry, ca, client = private_registry
    crane = shutil.which(os.environ["PACKSPHERE_TEST_CRANE"])
    assert crane is not None
    token = client.get(
        "/auth/token",
        params={"service": "packsphere", "scope": "repository:demo/tools:pull,push"},
        auth=("admin", TEST_PASSWORD),
    ).json()["token"]
    config = tmp_path / ".docker"
    config.mkdir(mode=0o700)
    credentials = config / "config.json"
    credentials.touch(mode=0o600)
    credentials.write_text(json.dumps({"auths": {registry: {"registrytoken": token}}}))
    source = tmp_path / "fixture.txt"
    source.write_bytes(b"PackSphere local crane test")
    with tarfile.open(tmp_path / "layer.tar", "w") as archive:
        archive.add(source, arcname=source.name)
    target = registry + "/demo/tools:stable"

    def invoke(*args):
        result = subprocess.run(  # noqa: S603 - opt-in local client, fixed arguments
            [crane, *args],
            cwd=tmp_path,
            env={
                "HOME": str(tmp_path),
                "DOCKER_CONFIG": str(config),
                "SSL_CERT_FILE": str(ca),
                "NO_PROXY": "127.0.0.1",
            },
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 0, result.stderr.replace(token, "[redacted]")
        return result.stdout.strip()

    try:
        invoke("append", "--oci-empty-base", "--new_layer", "layer.tar", "--new_tag", target)
        assert client.get("/v2/demo/tools/manifests/stable").status_code == 401
        digest = invoke("digest", target)
        invoke("pull", target, "layout", "--format", "oci")
    finally:
        credentials.unlink(missing_ok=True)
    root = tmp_path / "layout"
    index = json.loads((root / "index.json").read_bytes())
    assert index["manifests"][0]["digest"] == digest

    def verified(ref):
        data = (root / "blobs/sha256" / ref[7:]).read_bytes()
        assert "sha256:" + hashlib.sha256(data).hexdigest() == ref
        return data

    manifest = json.loads(verified(digest))
    verified(manifest["config"]["digest"])
    layer = manifest["layers"][0]["digest"]
    verified(layer)
    with tarfile.open(root / "blobs/sha256" / layer[7:]) as archive:
        assert archive.extractfile(source.name).read() == source.read_bytes()


@pytest.mark.skipif(not os.environ.get("PACKSPHERE_TEST_SKOPEO"), reason="Set PACKSPHERE_TEST_SKOPEO to opt in")
def test_real_skopeo_private_and_public(private_registry, tmp_path):
    import base64
    import json
    import tarfile
    import hashlib
    import gzip
    import shutil

    skopeo = shutil.which(os.environ["PACKSPHERE_TEST_SKOPEO"])
    assert skopeo
    registry, ca, client = private_registry
    token = client.get(
        "/auth/token",
        params={"service": "packsphere", "scope": "repository:demo/tools:pull,push"},
        auth=("admin", TEST_PASSWORD),
    ).json()["token"]
    source = tmp_path / "fixture.txt"
    source.write_bytes(b"PackSphere local skopeo test")
    with tarfile.open(tmp_path / "layer.tar", "w") as archive:
        archive.add(source, arcname=source.name)
    tar = (tmp_path / "layer.tar").read_bytes()
    layout = tmp_path / "layout"
    blobs = layout / "blobs/sha256"
    blobs.mkdir(parents=True)
    (layout / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}')

    def descriptor(kind, data):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        digest = hashlib.sha256(data).hexdigest()
        (blobs / digest).write_bytes(data)
        return {"mediaType": "application/vnd.oci.image." + kind, "digest": "sha256:" + digest, "size": len(data)}

    layer = descriptor("layer.v1.tar+gzip", gzip.compress(tar))
    config = descriptor(
        "config.v1+json",
        {
            "architecture": "amd64",
            "os": "linux",
            "rootfs": {"type": "layers", "diff_ids": ["sha256:" + hashlib.sha256(tar).hexdigest()]},
        },
    )
    manifest = descriptor(
        "manifest.v1+json",
        {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": config,
            "layers": [layer],
        },
    )
    (layout / "index.json").write_text(json.dumps({"schemaVersion": 2, "manifests": [manifest]}))
    target = "docker://" + registry + "/demo/tools:stable"
    policy = tmp_path / "policy.json"
    accept = [{"type": "insecureAcceptAnything"}]
    policy.write_text(
        json.dumps(
            {
                "default": [{"type": "reject"}],
                "transports": {"oci": {str(layout): accept}, "docker": {registry + "/demo/tools": accept}},
            }
        )
    )
    creds = tmp_path / "credentials.json"
    creds.touch(mode=0o600)
    creds.write_text(
        json.dumps({"auths": {registry: {"auth": base64.b64encode(f"admin:{TEST_PASSWORD}".encode()).decode()}}})
    )

    runtime = tmp_path / "run"
    runtime.mkdir(mode=0o700)
    anonymous = tmp_path / "anonymous.json"
    anonymous.touch(mode=0o600)
    anonymous.write_text(json.dumps({"auths": {}}))

    def copy(origin, destination, *access):
        result = subprocess.run(  # noqa: S603 - opt-in local client, fixed arguments
            [skopeo, "--policy", str(policy), "copy", "--preserve-digests", *access, origin, destination],
            cwd=tmp_path,
            env={
                "HOME": str(tmp_path),
                "XDG_RUNTIME_DIR": str(runtime),
                "SSL_CERT_FILE": str(ca),
                "NO_PROXY": "127.0.0.1",
            },
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 0, result.stderr

    try:
        copy("oci:" + str(layout), target, "--dest-authfile", str(creds))
        copy(target, "oci:" + str(tmp_path / "private"), "--src-authfile", str(creds))
    finally:
        creds.unlink(missing_ok=True)

    def visibility(value):
        assert (
            client.put(
                "/api/oci/demo/tools/visibility",
                headers={"Authorization": "Bearer " + token},
                json={"visibility": value},
            ).status_code
            == 200
        )

    visibility("public")
    params = {"service": "packsphere", "scope": "repository:demo/tools:pull"}
    anon = client.get("/auth/token", params=params).json()["token"]
    copy(target, "oci:" + str(tmp_path / "public"), "--src-authfile", str(anonymous))
    visibility("private")
    assert client.get("/auth/token", params=params).status_code == 401
    assert client.get("/v2/demo/tools/manifests/stable", headers={"Authorization": "Bearer " + anon}).status_code == 401
    for name in ("private", "public"):
        for entry in (manifest, layer, config):
            digest = entry["digest"][7:]
            assert (tmp_path / name / "blobs" / "sha256" / digest).read_bytes() == (blobs / digest).read_bytes()


def test_registry_login_does_not_grant_repository_access(private_registry):
    registry, _, client = private_registry
    for request in (client.get, client.head):
        ping = request("/v2/", headers={"Host": "untrusted.invalid"})
        assert ping.status_code == 401
        assert ping.headers["WWW-Authenticate"] == f'Bearer realm="https://{registry}/auth/token",service="packsphere"'
    assert client.get("/auth/token").status_code == 401
    assert client.get("/auth/token", auth=("admin", "incorrect")).status_code == 401
    login = client.get("/auth/token", params={"service": "packsphere"}, auth=("admin", TEST_PASSWORD))
    headers = {"Authorization": "Bearer " + login.json()["token"]}
    assert client.get("/v2/", headers=headers).status_code == 200
    assert client.get("/v2/demo/tools/tags/list", headers=headers).status_code == 403
    assert client.post("/v2/demo/tools/blobs/uploads/", headers=headers).status_code == 403
    assert client.get("/v2/", headers={"Authorization": "Bearer invalid"}).status_code == 401
