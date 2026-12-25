"""Offline recovery, publication, and failure handling using a byte-preserving object store."""

import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from starlette.responses import Response
import test_registry_s3 as scenarios
from ephemeral_credentials import TEST_JWT_SECRET, TEST_PASSWORD
from packsphere import config, registry_store as rs
from packsphere.storage import StorageError


@pytest.fixture
def local_registry(tmp_path, monkeypatch):
    objects = {}

    class Bucket:
        def upload_fileobj(self, stream, bucket, key, ExtraArgs):
            objects[bucket, key] = stream.read()

        def download_fileobj(self, bucket, key, stream):
            stream.write(objects[bucket, key])

    bucket = Bucket()
    monkeypatch.setitem(sys.modules, "boto3", SimpleNamespace(client=lambda *a, **kw: bucket))
    return config.Settings(
        storage_backend="s3",
        registry_backend="s3",
        storage_root=str(tmp_path / "local"),
        s3_bucket="local-registry",
        database_url=f"sqlite:///{tmp_path / 'catalog.db'}",
        jwt_secret=TEST_JWT_SECRET,
        bootstrap_password=TEST_PASSWORD,
    )


@pytest.mark.parametrize(
    "scenario", [scenarios.test_native_registry_recovery, scenarios.test_native_registry_interrupted_commit]
)
def test_local_recovery(scenario, local_registry, tmp_path):
    scenario(local_registry, tmp_path)


def test_registry_lifecycle(monkeypatch, local_registry, capsys):
    reg = scenarios.registry(local_registry)
    monkeypatch.setattr(config, "Settings", lambda: local_registry)

    def command(action):
        monkeypatch.setattr(sys, "argv", ["registry", action])
        rs.main()
        return json.loads(capsys.readouterr().out)

    first = command("initialize")
    with pytest.raises(StorageError, match="already"):
        reg.initialize()
    assert command("status") == first
    verify = Mock()
    with rs.worker_checkout(local_registry, write=True, verify=verify):
        path = reg.root / "oci/1/demo/tag"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"v1")
    verify.assert_called_once()
    path.unlink()
    assert command("restore")["files"] == 1
    with rs.worker_checkout(local_registry):
        assert path.read_bytes() == b"v1"
    with pytest.raises(ArithmeticError), rs.worker_checkout(local_registry, write=True):
        raise ArithmeticError
    assert command("status")["pending"] is False
    reg.begin(True)
    assert command("recover")["pending"] is False
    reg.store.bucket = "other"
    with pytest.raises(StorageError, match="bucket"):
        reg.state()
    with pytest.raises(StorageError), rs.worker_checkout(SimpleNamespace(registry_backend="bad")):
        pytest.fail("accepted unsupported backend")


@pytest.mark.parametrize("failure", ["lock", "begin", "finish", "dispatch", "recover"])
def test_unavailable_registry(local_registry, monkeypatch, failure):
    reg = scenarios.registry(local_registry)
    reg.initialize()

    async def dispatch(scope, receive, send):
        if failure in ("dispatch", "recover"):
            raise ArithmeticError
        await Response(b"published")(scope, receive, send)

    if failure == "lock":
        from contextlib import contextmanager

        @contextmanager
        def lock():
            raise OSError
            yield

        monkeypatch.setattr(reg, "lock", lock)
    elif failure != "dispatch":
        monkeypatch.setattr(reg, failure, Mock(side_effect=StorageError))
    client = TestClient(rs.RegistryMiddleware(dispatch, reg))
    if failure in ("dispatch", "recover"):
        with pytest.raises(ArithmeticError):
            client.post("/api/write")
        assert bool(reg.state().pending) == (failure == "recover")
    else:
        response = client.post("/api/write")
        assert response.status_code == 503 and response.json() == {"detail": "Registry storage unavailable"}
