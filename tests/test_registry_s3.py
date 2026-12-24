import os
import hashlib
import secrets
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import make_engine
from packsphere.registry_store import Registry, scan, key
from packsphere.storage import make_store, StorageError
from ephemeral_credentials import TEST_PASSWORD
from test_core import auth
from test_quota_postgres import postgres as postgres
import test_oci


def test_catalog_paths(tmp_path):
    for name in ("oci/2/../a", "oci//2/a", "/oci/1/a", "repositories/0/file", "secrets/2/file"):
        with pytest.raises(StorageError):
            key(name, "1" * 64)
    (tmp_path / "oci").symlink_to(tmp_path)
    with pytest.raises(StorageError):
        scan(tmp_path)


def registry(cfg):
    return Registry(make_engine(cfg), Path(cfg.storage_root), make_store(cfg))


@pytest.fixture
def config(tmp_path):
    endpoint = os.getenv("PACKSPHERE_TEST_S3_URL")
    if not endpoint:
        pytest.skip("Disposable Garage required")
    assert endpoint == "http://127.0.0.1:43900"
    return Settings(
        storage_backend="s3",
        registry_backend="s3",
        storage_root=str(tmp_path / "local"),
        s3_bucket="ps327-target",
        s3_encryption="none",
        s3_endpoint_url=endpoint,
        s3_region="garage",
        database_url=f"sqlite:///{tmp_path / 'catalog.db'}",
        jwt_secret=secrets.token_urlsafe(48),
        bootstrap_password=TEST_PASSWORD,
    )


def test_native_registry_recovery(config, tmp_path):
    reg = registry(config)
    for fmt in ("apt", "rpm"):
        folder = reg.root / "repositories" / "1" / "demo" / fmt / "stable" / "dist"
        for gen in ("a" * 32, "b" * 32):
            target = folder / "generations" / gen
            target.mkdir(parents=True)
            (target / "index.bin").write_bytes(gen.encode())
            (target / "SHA256SUMS").write_text(hashlib.sha256(gen.encode()).hexdigest() + "  index.bin\n")
        (folder / "CURRENT").write_text("a" * 32)
    reg.initialize()
    with TestClient(create_app(config)) as client:
        assert client.get("/api/info").json()["oci_storage"] == "s3"
        test_oci.test_oci_manifest_blob_and_isolation(client)
        test_oci.test_chunked_upload_resume_digest_and_cancel(client)
        headers = auth(client)
        for fmt in ("apt", "rpm"):
            url = f"/repositories/default/demo/{fmt}/stable/dist/"
            assert client.get(url + "index.bin").content == b"a" * 32
            assert (
                client.post(
                    "/api/tenants/default" + url.replace("/default/", "/") + "rollback/" + "b" * 32, headers=headers
                ).status_code
                == 200
            )
    cold = config.model_copy(update={"storage_root": str(tmp_path / "fresh")})
    with TestClient(create_app(cold)) as client:
        for fmt in ("apt", "rpm"):
            url = f"/repositories/default/demo/{fmt}/stable/dist/index.bin"
            assert client.get(url, headers={"Range": "bytes=1-7"}).content == b"b" * 7
            assert (
                client.get(
                    url.replace("/repositories/", "/snapshots/").replace("index.bin", "a" * 32 + "/index.bin")
                ).content
                == b"a" * 32
            )
        assert client.get("/v2/images/demo/manifests/v1").json()["schemaVersion"] == 2
        digest = hashlib.sha256(b"oci blob bytes").hexdigest()
        assert client.get("/v2/images/demo/blobs/sha256:" + digest).content == b"oci blob bytes"
        assert client.get("/v2/images/demo/tags/list").json()["tags"] == ["v1"]


def test_native_registry_interrupted_commit(config, tmp_path):
    reg = registry(config)
    reg.initialize()
    reader = registry(config.model_copy(update={"storage_root": str(tmp_path / "fresh")}))
    token = reg.begin(True)
    with pytest.raises(StorageError):
        reader.begin(True)
    path = reg.root / "oci/1/demo/visibility.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(b'{"private":true}')
    with patch.object(reg.store.client, "upload_fileobj", side_effect=OSError):
        with pytest.raises(OSError):
            reg.finish(token)
    with pytest.raises(StorageError):
        reader.begin(False)
    reg.recover()
    with pytest.raises(StorageError):
        reg.publish(token, scan(reg.root))
    reader.begin(False)
    assert scan(reader.root) == scan(reg.root)
    with patch.object(reader.store.client, "download_fileobj", side_effect=lambda b, k, f: f.write(b"bad")):
        with pytest.raises(StorageError):
            reader.checkout(reader.state(), force=True)
        assert scan(reader.root) == scan(reg.root)


@pytest.mark.parametrize("kind", ["apt", "rpm"])
def test_native_registry_packages(config, tmp_path, postgres, kind):
    env = "PACKSPHERE_TEST_DEB" if kind == "apt" else "PACKSPHERE_TEST_RPM"
    if not os.getenv(env):
        pytest.skip("Disposable package required")
    package = Path(os.environ[env])
    content = package.read_bytes()
    cfg = config.model_copy(update={"database_url": postgres.url.render_as_string(hide_password=False)})
    reg = registry(cfg)
    reg.initialize()
    with TestClient(create_app(cfg)) as client:
        h = auth(client)
        base = "/api/tenants/default"
        res = client.post(
            base + "/artifacts/" + package.name + "?visibility=public",
            headers=h,
            files={"file": (package.name, content)},
        )
        assert res.status_code == 201
        request = dict(project="native", kind=kind, distribution="lab", artifact_names=[package.name])
        result = client.post(base + "/publish", headers=h, json=request)
        assert result.status_code == 201, result.text
        generation = result.json()["generation"]
    restored = cfg.model_copy(update={"storage_root": str(tmp_path / "after")})
    with TestClient(create_app(restored)) as client:
        prefix = f"/default/native/{kind}/stable/lab/"
        index = "dists/lab/Release" if kind == "apt" else "repodata/repomd.xml"
        path = ("pool/main/" if kind == "apt" else "Packages/") + package.name
        metadata = client.get("/repositories" + prefix + index)
        assert metadata.status_code == 200 and len(metadata.content) > 40
        assert client.get("/snapshots" + prefix + generation + "/" + path).content == content
    from packsphere.registry_store import worker_checkout

    with worker_checkout(restored, write=True):
        assert (Path(restored.storage_root) / "repositories").is_dir()
        with pytest.raises(StorageError):
            reg.begin(True)
    assert not reg.state().pending


def test_worker_legacy_default_and_unknown_backend():
    from types import SimpleNamespace
    from packsphere.registry_store import worker_checkout

    with worker_checkout(SimpleNamespace(storage_backend="local"), write=True):
        pass
    with (
        pytest.raises(StorageError, match="Unknown registry backend"),
        worker_checkout(SimpleNamespace(registry_backend="unknown"), write=True),
    ):
        pytest.fail("Unknown registry reached a writer")
