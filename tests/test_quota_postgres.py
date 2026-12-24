"""Opt-in real PostgreSQL checks. Each test owns a random, otherwise empty schema."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
from threading import Barrier
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from ephemeral_credentials import TEST_PASSWORD
from packsphere.app import create_app
from packsphere.config import Settings
from packsphere.db import Base, User, Tenant, LedgerEvent, OutboxEvent, AuditRecord, OCIUploadOwner
from packsphere.reservations import reserve, ReservationError
from packsphere.usage_metering import record
from test_core import auth, SECRET


@pytest.fixture
def postgres():
    url = os.getenv("PACKSPHERE_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Set PACKSPHERE_TEST_POSTGRES_URL to a disposable PostgreSQL test database")
    target = make_url(url).set(drivername="postgresql+psycopg")
    assert make_url(url).get_backend_name() == "postgresql"
    schema = "packsphere_quota_" + uuid.uuid4().hex
    admin = create_engine(target)
    scoped = target.update_query_dict({"options": f"-csearch_path={schema} -cstatement_timeout=15000"})
    engine = create_engine(scoped)
    with admin.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        # Simulate r326 -> r327 and a second invocation of the additive migration.
        Base.metadata.create_all(
            engine, tables=[t for t in Base.metadata.sorted_tables if t is not OCIUploadOwner.__table__]
        )
        ddl = (Path(__file__).parents[1] / "migrations/0011_oci_upload_owners.sql").read_text()
        with engine.begin() as conn:
            conn.exec_driver_sql(ddl)
            conn.exec_driver_sql(ddl)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        admin.dispose()


def test_cross_tenant_http_admission_and_audit(postgres, tmp_path):
    settings = Settings(
        database_url=postgres.url.render_as_string(hide_password=False),
        storage_root=str(tmp_path),
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
        jwt_secret=SECRET,
    )
    with TestClient(create_app(settings)) as first, TestClient(create_app(settings)) as second:
        admin = auth(first)
        for slug in ("alpha", "bravo"):
            result = first.post("/api/tenants", json={"slug": slug}, headers=admin)
            assert result.status_code == 201, result.text
        assert first.patch("/api/admin/users/1/quota", json={"quota_bytes": 8}, headers=admin).status_code == 200
        publish = first.post(
            "/api/tenants/bravo/credentials",
            headers=admin,
            json={"label": "publish", "scope": "publish", "lifetime_minutes": 15},
        ).json()["token"]
        publisher = {"Authorization": "Bearer " + publish}
        barrier = Barrier(2, timeout=10)
        payload = b"sixsix"

        def send(client, is_oci):
            barrier.wait()
            if is_oci:
                digest = hashlib.sha256(payload).hexdigest()
                return client.post(
                    "/v2/bravo/tools/blobs/uploads/?digest=sha256:" + digest, headers=publisher, content=payload
                )
            return client.post("/api/tenants/alpha/artifacts/test", headers=admin, files={"file": ("x", payload)})

        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(send, first, False), pool.submit(send, second, True)]
            assert sorted(job.result().status_code for job in jobs) == [201, 413]
        assert (
            first.post("/api/ci/bravo/artifacts/over", headers=publisher, files={"file": ("x", b"123")}).status_code
            == 413
        )
        assert (
            first.post("/api/ci/bravo/artifacts/fits", headers=publisher, files={"file": ("x", b"12")}).status_code
            == 201
        )
        with Session(postgres) as db:
            assert db.scalar(select(func.sum(LedgerEvent.quantity))) == 8
            assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 2
            keys = set(db.scalars(select(AuditRecord.request_id)))
            intents = [k.removesuffix(":intent") for k in keys if k.endswith(":intent")]
            assert intents and all(key + ":outcome" in keys for key in intents)
            assert max(map(len, keys)) <= 36


def test_cross_tenant_reservations_and_usage_replay(postgres):
    with Session(postgres) as db:
        db.add(User(id=1, username="owner", password_hash="x", quota_bytes=8))
        db.flush()
        db.add_all([Tenant(id=i, slug=f"tenant{i}", owner_id=1) for i in [1, 2]])
        db.commit()
    barrier = Barrier(2, timeout=10)

    def admit(tid):
        with Session(postgres) as db:
            barrier.wait()
            try:
                reserve(db, tid, 1, 6, "hold")
                db.commit()
                return True
            except ReservationError as exc:
                assert "User quota" in str(exc)
                return False

    def meter(_):
        with Session(postgres) as db:
            barrier.wait()
            inserted = record(db, 1, "upload-test", "upload_bytes", 6)
            db.commit()
            return inserted

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(admit, [1, 2])) == [False, True]
        assert sorted(pool.map(meter, [1, 2])) == [False, True]
    with Session(postgres) as db:
        assert db.scalar(select(func.count()).select_from(LedgerEvent)) == 1
        assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 1


def test_registered_mutations_and_metered_reads_block_during_capture(postgres, tmp_path, monkeypatch):
    from sqlalchemy import text
    from packsphere.audit import requires_durable_preflight
    from packsphere.writer_fencing import writer_lock_key
    import re

    resource = "capture-" + uuid.uuid4().hex
    monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", resource)
    settings = Settings(
        database_url=postgres.url.render_as_string(hide_password=False),
        storage_root=str(tmp_path),
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
        jwt_secret=SECRET,
    )
    app = create_app(settings)

    def mutations(routes, prefix=""):
        for route in routes:
            if hasattr(route, "original_router"):
                yield from mutations(route.original_router.routes, prefix + route.include_context.prefix)
            for method in set(getattr(route, "methods", None) or ()) & {"POST", "PUT", "PATCH", "DELETE"}:
                path = prefix + route.path
                if path != "/dav" and not path.startswith("/dav/"):  # Explicitly read-only, writes always refused.
                    yield method, path

    matrix = set(mutations(app.routes))
    assert len(matrix) >= 50 and any(path.startswith("/v2/") for _, path in matrix)
    with TestClient(app) as client:
        with postgres.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": writer_lock_key(resource)})
            for method, path in sorted(matrix):
                if path not in {"/api/login", "/api/logout"}:
                    assert requires_durable_preflight(method, path), (method, path)
                result = client.request(method, re.sub(r"\{[^}]+\}", "probe", path))
                assert result.status_code == 503 and result.json()["detail"] == "Recovery capture active", (
                    method,
                    path,
                )
            for prefix in ("files", "repositories", "snapshots", "dav", "v2", "api"):
                assert client.get("/" + prefix + "/probe").status_code == 503
            assert client.get("/healthz").status_code == 200
        assert client.get("/api/info").status_code == 200
        assert client.get("/snapshots/probe").status_code == 404
        print(f"Capture excluded {len(matrix)} HTTP mutations and six read namespaces")
