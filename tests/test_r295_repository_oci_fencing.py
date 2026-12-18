"""Fenced OCI and APT/RPM mutations share the capture lock namespace."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from packsphere import oci, repositories


def test_repository_publish_fence_spans_local_lock_and_publication(tmp_path):
    state = {"locked": False, "checks": 0}

    @contextmanager
    def fence(engine, resource):
        assert (engine, resource) == ("engine", "capture-all")
        state["locked"] = True

        def check():
            assert state["locked"]
            state["checks"] += 1

        try:
            yield check
        finally:
            state["locked"] = False

    def fake_publish(*args):
        assert state["locked"]
        return {"published": True}

    with (
        patch.object(repositories, "coordinated_writer_lock", fence),
        patch.object(repositories, "_publish_unlocked", side_effect=fake_publish),
    ):
        result = repositories.publish(
            tmp_path, 1, "demo", "apt", "stable", "noble", [], fencing_engine="engine", fencing_resource="capture-all"
        )
    assert result == {"published": True}
    assert state == {"locked": False, "checks": 2}


def test_repository_publish_rejects_partial_fencing_configuration(tmp_path):
    with pytest.raises(repositories.PublishError, match="together"):
        repositories.publish(tmp_path, 1, "demo", "apt", "stable", "noble", [], fencing_engine="engine")
    assert not (tmp_path / "repositories").exists()


def test_repository_publish_busy_fence_prevents_publication(tmp_path):
    @contextmanager
    def busy(engine, resource):
        raise RuntimeError("capture busy")
        yield

    with (
        patch.object(repositories, "coordinated_writer_lock", busy),
        patch.object(repositories, "_publish_unlocked") as publisher,
    ):
        with pytest.raises(RuntimeError, match="capture busy"):
            repositories.publish(
                tmp_path,
                1,
                "demo",
                "apt",
                "stable",
                "noble",
                [],
                fencing_engine="engine",
                fencing_resource="capture-all",
            )
        publisher.assert_not_called()


def test_oci_fencing_blocks_all_mutating_entrypoints(tmp_path):
    @contextmanager
    def busy(engine, resource):
        assert (engine, resource) == ("engine", "capture-all")
        raise RuntimeError("capture busy")
        yield

    app = FastAPI()
    app.include_router(
        oci.router(
            tmp_path,
            lambda slug: SimpleNamespace(id=1),
            lambda *a, **kw: None,
            1024,
            fencing_engine="engine",
            fencing_resource="capture-all",
        )
    )
    client = TestClient(app)
    with patch.object(oci, "coordinated_writer_lock", busy):
        for method, path in [
            ("PUT", "/api/oci/demo/repo/visibility"),
            ("POST", "/v2/demo/repo/blobs/uploads/"),
            ("PATCH", "/v2/demo/repo/blobs/uploads/00000000-0000-0000-0000-000000000000"),
            ("PUT", "/v2/demo/repo/manifests/latest"),
        ]:
            with pytest.raises(RuntimeError, match="capture busy"):
                client.request(method, path)
    assert not (tmp_path / "oci").exists()


def test_oci_rejects_partial_fencing_configuration(tmp_path):
    with pytest.raises(ValueError, match="together"):
        oci.router(tmp_path, lambda slug: None, lambda *args: None, 1024, fencing_resource="capture-all")


def test_oci_capture_busy_returns_service_unavailable(tmp_path):
    from packsphere.writer_fencing import WriterFenceBusy

    @contextmanager
    def busy(engine, resource):
        raise WriterFenceBusy("capture active")
        yield

    app = FastAPI()
    app.include_router(
        oci.router(
            tmp_path,
            lambda slug: SimpleNamespace(id=1),
            lambda *a, **kw: None,
            1024,
            fencing_engine="engine",
            fencing_resource="capture-all",
        )
    )
    with patch.object(oci, "coordinated_writer_lock", busy):
        client = TestClient(app)
        response = client.post("/v2/demo/repo/blobs/uploads/")
        assert response.status_code == 503
        response = client.post("/api/oci/demo/repo/uploads/maintenance?dry_run=false")
        assert response.status_code == 503
        # The dry-run is read-only and does not require the writer lock.
        response = client.post("/api/oci/demo/repo/uploads/maintenance?dry_run=true")
        assert response.status_code == 200
    assert not (tmp_path / "oci").exists()


def test_repository_capture_busy_returns_publish_error(tmp_path):
    from packsphere.writer_fencing import WriterFenceBusy

    @contextmanager
    def busy(engine, resource):
        raise WriterFenceBusy("capture active")
        yield

    with patch.object(repositories, "coordinated_writer_lock", busy):
        with pytest.raises(repositories.PublishError, match="Recovery capture"):
            repositories.publish(
                tmp_path,
                1,
                "demo",
                "apt",
                "stable",
                "noble",
                [],
                fencing_engine="engine",
                fencing_resource="capture-all",
            )


def test_storage_factory_wires_same_resource(tmp_path):
    from packsphere.storage import make_store
    from packsphere.config import Settings

    settings = Settings(storage_root=str(tmp_path), storage_backend="local", jwt_secret="a" * 40)
    store = make_store(settings, fencing_engine="engine", fencing_resource="capture-all")
    assert (store.fencing_engine, store.fencing_resource) == ("engine", "capture-all")


def test_app_rejects_writer_fencing_with_sqlite(tmp_path, monkeypatch):
    from packsphere.app import create_app
    from packsphere.config import Settings

    monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", "capture-all")
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'db.sqlite'}", storage_root=str(tmp_path), jwt_secret="a" * 40
    )
    with pytest.raises(RuntimeError, match="requires PostgreSQL"):
        create_app(settings)
