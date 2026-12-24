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
        # Exercise every mutation without credentials outside the capture window.
        # Check each unique request pair, not just aggregate record counts.
        with Session(postgres) as db:
            cursor = db.scalar(select(func.max(AuditRecord.id))) or 0
            for method, path in sorted(matrix):
                result = client.request(method, re.sub(r"\{[^}]+\}", "probe", path), follow_redirects=False)
                assert 400 <= result.status_code < 500, (method, path, result.status_code)
                records = db.scalars(select(AuditRecord).where(AuditRecord.id > cursor).order_by(AuditRecord.id)).all()
                outcomes = [r for r in records if r.request_id.endswith(":outcome")]
                assert len(outcomes) == 1, (method, path)
                outcome = outcomes[0]
                assert outcome.method == method and outcome.status_code == result.status_code
                if requires_durable_preflight(method, path):
                    intents = [r for r in records if r.action == "security.preflight"]
                    assert len(intents) == 1 and intents[0].request_id == outcome.request_id[:-8] + ":intent"
                    assert intents[0].id < outcome.id
                cursor = records[-1].id
        print(f"Capture excluded {len(matrix)} HTTP mutations and six read namespaces")


def test_one_acknowledgement_across_api_replicas(postgres, tmp_path):
    from packsphere.db import GlobalJob

    settings = Settings(
        database_url=postgres.url.render_as_string(hide_password=False),
        storage_root=str(tmp_path),
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
        jwt_secret=SECRET,
    )
    with TestClient(create_app(settings)) as first, TestClient(create_app(settings)) as second:
        admin = auth(first)
        with Session(postgres) as db, db.begin():
            job = GlobalJob(kind="direct.verify", status="failed", payload="{}", attempts=1)
            db.add(job)
            db.flush()
            path = f"/api/admin/jobs/{job.id}/acknowledge"
        barrier = Barrier(2, timeout=10)

        def acknowledge(client):
            barrier.wait()
            return client.post(path, headers=admin).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(acknowledge, [first, second])) == [200, 409]
        with Session(postgres) as db:
            assert db.scalars(select(GlobalJob)).one().status == "acknowledged"
            assert db.scalars(select(AuditRecord).filter_by(action="admin.job.acknowledge")).one().resource == path
            events = db.scalars(select(AuditRecord).filter_by(action="admin.post")).all()
            assert {row.status_code for row in events} >= {200, 409}


def test_postgres_oci_reachability_and_grace(postgres, tmp_path):
    from test_oci_lifecycle import exercise_tag_gc, prepare_repo

    settings = Settings(
        database_url=postgres.url.render_as_string(hide_password=False),
        storage_root=str(tmp_path / "storage"),
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
        jwt_secret=SECRET,
    )
    with TestClient(create_app(settings)) as client:
        exercise_tag_gc(client, prepare_repo(client, tmp_path, postgres))


def test_postgres_non_fiscal_closeout_after_reconnect(postgres):
    from packsphere.billing_review import transition
    from packsphere.billing_receipts import record
    from packsphere.billing_closeout import closeout, verify_closeout
    from test_billing_closeout_r160 import draft

    with Session(postgres) as db:
        db.add(User(id=1, username="tester", password_hash="disabled"))
        db.flush()
        db.add_all([Tenant(id=1, slug="alpha", owner_id=1), Tenant(id=2, slug="beta", owner_id=1)])
        db.commit()
        first = draft(db, 1, "primary")
        draft(db, 1, "second")
        draft(db, 2, "independent")
        transition(db, 1, first, action="reviewed", actor_id=1, expected_sha256="0" * 64)
        record(db, 1, first, actor_id=1, reference="sandbox-receipt", amount_minor=100)
        before = closeout(db, 1, page_size=1)
    postgres.dispose()
    with Session(postgres) as db:
        result = closeout(db, 1, page_size=3)
        assert before == result and verify_closeout(result)
        assert result["count"] == 2 and result["summary"]["recorded_minor"] == 100
        assert closeout(db, 2)["summary"]["recorded_minor"] == 0
        assert not result["fiscal_invoice"] and not result["verified_payment"]


def test_queue_transitions_require_durable_audit(postgres, monkeypatch):
    from packsphere import jobqueue as queue
    from packsphere.db import GlobalJob

    def unavailable(*args, **kwargs):
        raise RuntimeError("audit sink offline")

    with Session(postgres) as db:
        exhausted = queue.enqueue(db, "backup", {})
        pending = queue.enqueue(db, "backup", {})
        db.get(GlobalJob, exhausted).attempts = queue.MAX_ATTEMPTS
        db.commit()
        with monkeypatch.context() as patch:
            patch.setattr(queue, "append_in_business_transaction", unavailable)
            with pytest.raises(RuntimeError, match="audit sink offline"):
                queue.claim(db)
        assert db.get(GlobalJob, exhausted).status == "queued"
        job = queue.claim(db)
        assert job.id == pending and db.get(GlobalJob, exhausted).status == "failed"
        token = job.lease_token
        with monkeypatch.context() as patch:
            patch.setattr(queue, "append_in_business_transaction", unavailable)
            with pytest.raises(RuntimeError, match="audit sink offline"):
                queue.finish(db, pending, token=token)
        assert db.get(GlobalJob, pending).status == "running"
        assert queue.finish(db, pending, token=token)
        assert not queue.finish(db, pending, token=token)
        events = db.scalars(select(AuditRecord).where(AuditRecord.action.like("queue.%")).order_by(AuditRecord.id))
        assert [(row.action, row.resource) for row in events] == [
            ("queue.exhausted", f"/queue/{exhausted}/attempt/{queue.MAX_ATTEMPTS}"),
            ("queue.claim", f"/queue/{pending}/attempt/1"),
            ("queue.completed", f"/queue/{pending}/attempt/1"),
        ]


def _pause_upload(settings, phase, channel):
    """Stop only a disposable child at a real persistence boundary."""
    import stat
    import threading
    from packsphere import audit

    fsync, append, event = os.fsync, audit.append_in_business_transaction, audit.event

    def pause(point):
        if point == phase:
            channel.send(point)
            if not threading.Event().wait(45):
                raise TimeoutError("interruption deadline exceeded")

    def sync(fd):
        fsync(fd)
        pause("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")

    def business(db, **kwargs):
        result = append(db, **kwargs)
        if kwargs["action"] == "tenant.artifact.upload":
            db.flush()
            pause("before_commit")
        return result

    def outcome(db, **kwargs):
        final = kwargs.get("action") == "api.post" and kwargs.get("status_code") == 201
        if final:
            pause("after_commit")
        result = event(db, **kwargs)
        if final:
            pause("after_outcome")
        return result

    with TestClient(create_app(settings)) as client:
        token = client.post("/api/login", json={"username": "admin", "password": settings.bootstrap_password}).json()[
            "access_token"
        ]
        os.fsync, audit.append_in_business_transaction, audit.event = sync, business, outcome
        client.post(
            "/api/tenants/default/artifacts/rehearsal.bin",
            headers={"Authorization": "Bearer " + token},
            files={"file": ("rehearsal.bin", b"checkpoint")},
        )
        raise RuntimeError("persistence checkpoint was not reached")


@pytest.mark.parametrize("phase", ["file", "directory", "before_commit", "after_commit", "after_outcome"])
def test_writer_process_interruption(postgres, tmp_path, monkeypatch, phase):
    from datetime import timedelta
    from packsphere.db import Artifact

    resource = "interrupt-" + uuid.uuid4().hex
    monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", resource)
    settings = Settings(
        database_url=postgres.url.render_as_string(hide_password=False),
        storage_root=str(tmp_path),
        bootstrap_user="admin",
        bootstrap_password=TEST_PASSWORD,
        jwt_secret=SECRET,
    )

    interrupt(postgres, resource, _pause_upload, settings, phase)
    committed = phase in ("after_commit", "after_outcome")
    with Session(postgres) as db:
        intent = db.scalars(select(AuditRecord).filter_by(action="security.preflight")).one()
        event_id = intent.id
        assert len(
            db.scalars(select(AuditRecord).filter_by(request_id=intent.request_id[:-7] + ":outcome")).all()
        ) == int(phase == "after_outcome")
        assert len(db.scalars(select(AuditRecord).filter_by(action="tenant.artifact.upload")).all()) == int(committed)
        assert len(db.scalars(select(Artifact)).all()) == int(committed)
        for model in (LedgerEvent, OutboxEvent):
            assert db.scalar(select(func.count()).select_from(model)) == int(committed)
        # Age the isolated intent beyond the review threshold without a five minute sleep.
        intent.occurred_at -= timedelta(minutes=10)
        db.commit()
    with TestClient(create_app(settings)) as app:
        headers = auth(app)
        url = "/api/admin/audit/unresolved"
        pending = app.get(url, headers=headers).json()
        if phase == "after_outcome":
            assert pending == []
        else:
            assert [r["id"] for r in pending] == [event_id]
            decision = "applied" if committed else "aborted"
            review = f"{url}/{event_id}/review?decision={decision}"
            assert app.post(review, headers=headers).status_code == 200
            assert app.post(review, headers=headers).status_code == 409
            assert app.get(url, headers=headers).json() == []
        response = app.get("/files/default/rehearsal.bin", headers=headers)
        assert response.status_code == (200 if committed else 404)
        if committed:
            assert response.content == b"checkpoint"


def interrupt(postgres, resource, target, settings, phase):
    import multiprocessing
    import time
    from sqlalchemy import text
    from packsphere.writer_fencing import writer_lock_key

    def capture():
        with postgres.begin() as conn:
            return conn.scalar(text("select pg_try_advisory_xact_lock(:k)"), {"k": writer_lock_key(resource)})

    ctx = multiprocessing.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    child = ctx.Process(target=target, args=(settings, phase, writer))
    child.start()
    writer.close()
    try:
        assert reader.poll(30) and reader.recv() == phase
        assert not capture()
    finally:
        reader.close()
        if child.is_alive():
            child.kill()
        child.join(timeout=10)
    assert child.exitcode is not None and child.exitcode < 0
    deadline = time.monotonic() + 10
    while not capture():
        assert time.monotonic() < deadline
        time.sleep(0.05)


def _pause_outbox(url, phase, channel):
    import threading
    from sqlalchemy import event
    from packsphere import outbox
    from packsphere.db import session_factory

    factory = session_factory(create_engine(url))

    @event.listens_for(Session, "after_flush")
    def pause(db, _):
        if any(isinstance(row, OutboxEvent) and (row.delivered or row.attempts) for row in db.dirty):
            channel.send(phase)
            threading.Event().wait(45)
            raise TimeoutError("interruption deadline exceeded")

    def handle(db, row):
        if phase == "retry":
            raise RuntimeError("handler unavailable")

    outbox.dispatch_batch(factory, handler=handle)
    raise RuntimeError("outbox checkpoint was not reached")


@pytest.mark.parametrize("phase", ["delivered", "retry"])
def test_worker_process_interruption(postgres, monkeypatch, phase):
    from packsphere import outbox
    from packsphere.db import session_factory

    resource = "worker-" + uuid.uuid4().hex
    monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", resource)
    factory = session_factory(postgres)
    with factory.begin() as db:
        db.add(User(id=1, username="worker", password_hash="disabled"))
        db.flush()
        db.add(Tenant(id=1, owner_id=1, slug="worker"))
        db.flush()
        db.add(OutboxEvent(id=1, tenant_id=1, event_key="local", event_type="test", payload="{}"))
    interrupt(postgres, resource, _pause_outbox, postgres.url.render_as_string(hide_password=False), phase)
    with factory() as db:
        row = db.get(OutboxEvent, 1)
        assert not row.delivered and not row.attempts and not row.dead_letter
    recovered = []
    for n in (1, 0):
        assert outbox.dispatch_batch(factory, handler=lambda db, row: recovered.append(row.id)) == n
    assert recovered == [1]
