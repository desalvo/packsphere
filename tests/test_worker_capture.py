"""Cooperative worker barriers, with optional live PostgreSQL contention."""

import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from metering_lab import isolated_metering_db

from packsphere import (
    audit_cli,
    mirror_reconcile,
    oci_maintenance,
    oci_metering_reconcile,
    outbox,
    publication_journal,
    publication_recovery_worker,
    reservation_worker,
    storage_integration,
    storage_metering,
    worker,
)
from packsphere.db import OutboxEvent, Tenant, User, session_factory
from packsphere.writer_fencing import WriterFenceBusy, configured_writer, guard_transaction, writer_lock_key

RESOURCE = "PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE"


def test_guard_is_optional_but_fails_closed_when_misconfigured(monkeypatch, tmp_path):
    monkeypatch.delenv(RESOURCE, raising=False)
    guard_transaction(None)
    with configured_writer() as verify:
        verify()
    monkeypatch.setenv(RESOURCE, " ")
    with pytest.raises(ValueError, match="identity"):
        guard_transaction(None)
    monkeypatch.setenv(RESOURCE, "capture")
    monkeypatch.setenv("PACKSPHERE_DATABASE_URL", f"sqlite:///{tmp_path / 'sandbox.db'}")
    engine = create_engine("sqlite://")
    try:
        with Session(engine) as db:
            guard_transaction(db, dry_run=True)
            with pytest.raises(ValueError, match="PostgreSQL"):
                guard_transaction(db)
        with pytest.raises(ValueError, match="PostgreSQL"), configured_writer():
            pytest.fail("unexpected write permission")
    finally:
        engine.dispose()


def test_a_deferred_cleanup_is_not_reported_as_success(monkeypatch, tmp_path):
    def busy(*args, **kwargs):
        raise WriterFenceBusy()

    def unexpected(report):
        pytest.fail("blocked pass was reported as completed")

    stop = threading.Event()
    waits = []

    def interrupted_wait(delay):
        waits.append(delay)
        stop.set()

    monkeypatch.setattr(stop, "wait", interrupted_wait)
    monkeypatch.setattr(reservation_worker, "sweep", busy)
    assert reservation_worker.run_loop(None, stop_event=stop, on_result=unexpected) == 0
    stop.clear()
    monkeypatch.setattr(publication_recovery_worker, "sweep", busy)
    assert publication_recovery_worker.run_periodic(None, tmp_path, stop_event=stop, on_report=unexpected) == 0
    stop.clear()
    monkeypatch.setattr(worker, "dispatch_batch", busy)
    worker.run_loop(None, stop=stop)
    assert waits == [30, 30, 5]


@pytest.fixture
def lab(tmp_path, monkeypatch):
    url = os.getenv("PACKSPHERE_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("set PACKSPHERE_TEST_POSTGRES_URL to a disposable PostgreSQL instance")
    resource = "worker-" + uuid.uuid4().hex
    monkeypatch.setenv(RESOURCE, resource)
    monkeypatch.setenv("PACKSPHERE_DATABASE_URL", url)
    monkeypatch.setenv("PACKSPHERE_STORAGE_BACKEND", "local")
    monkeypatch.setenv("PACKSPHERE_STORAGE_ROOT", str(tmp_path))
    with isolated_metering_db(tmp_path) as engine:
        factory = session_factory(engine)
        with factory.begin() as db:
            db.add(User(id=1, username="worker", password_hash="fixture"))
            db.flush()
            db.add(Tenant(id=1, owner_id=1, slug="worker"))
            db.flush()
            db.add(OutboxEvent(id=1, tenant_id=1, event_key="local", event_type="test", payload="{}"))
        yield engine, factory, writer_lock_key(resource)


def _capture_available(engine, key):
    with engine.begin() as db:
        return db.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": key})


def test_each_outbox_event_and_retry_is_fenced_until_commit(lab):
    engine, factory, key = lab
    observed = []

    def handle(db, event):
        observed.append(_capture_available(engine, key))
        if len(observed) == 1:
            raise RuntimeError("handler unavailable")

    with pytest.raises(RuntimeError, match="handler unavailable"):
        outbox.dispatch_batch(factory, handler=handle)
    assert _capture_available(engine, key)
    with factory.begin() as db:
        row = db.get(OutboxEvent, 1)
        assert not row.delivered and row.attempts == 1
        row.next_attempt_at = None
    assert outbox.dispatch_batch(factory, handler=handle) == 1
    assert observed == [False, False]
    assert _capture_available(engine, key)
    with factory() as db:
        guard_transaction(db)
        assert not _capture_available(engine, key)
        db.rollback()
        assert _capture_available(engine, key)
    with Session(engine.execution_options(isolation_level="AUTOCOMMIT")) as db:
        with pytest.raises(ValueError, match="transactional PostgreSQL"):
            guard_transaction(db)


def test_capture_blocks_pending_writes_without_marking_events_failed(lab, tmp_path):
    engine, factory, key = lab
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
        for operation in (
            lambda: worker.run_loop(factory, once=True),
            lambda: reservation_worker.run_loop(factory, tenant_id=1, once=True),
            lambda: publication_recovery_worker.run_periodic(factory, tmp_path, once=True, dry_run=False),
            lambda: storage_integration.sample_integrated(factory, tmp_path),
            lambda: storage_metering.sample_current_hour(factory, tmp_path),
            lambda: publication_journal.main(["--apply-verified"]),
            lambda: oci_metering_reconcile.main(["--apply"]),
            lambda: audit_cli.run(audit_cli.build_parser().parse_args(["prune", "--confirm"]), factory),
        ):
            with pytest.raises(WriterFenceBusy):
                operation()
        with factory() as db:
            with pytest.raises(WriterFenceBusy):
                outbox.requeue_dead_letter(db, 1, 1)
            with pytest.raises(WriterFenceBusy):
                outbox.review_dead_letters(db, 1, apply=True)
            assert outbox.review_dead_letters(db, 1)["dry_run"]
            event = db.get(OutboxEvent, 1)
            assert event.attempts == 0 and not event.delivered
        assert reservation_worker.sweep(factory, dry_run=True)["dry_run"]
        assert publication_recovery_worker.sweep(factory, tmp_path)["dry_run"]
    assert reservation_worker.sweep(factory)["tenants_examined"] == 1
    assert publication_recovery_worker.sweep(factory, tmp_path, dry_run=False)["committed"] == 0
    assert _capture_available(engine, key)


def test_capture_blocks_posix_cleanup_and_mirror_repair(lab, tmp_path, monkeypatch):
    engine, _, key = lab
    repo = tmp_path / "oci" / "1" / "demo"
    part = repo / "uploads" / (str(uuid.uuid4()) + ".part")
    staging = repo / "blobs" / "sha256" / ".upload-abandoned"
    for path in (part, staging):
        path.parent.mkdir(parents=True)
        path.write_bytes(b"fixture")
        os.utime(path, (1, 1))
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
        with pytest.raises(WriterFenceBusy):
            oci_maintenance.main(["--once", "--staging"])
        with pytest.raises(WriterFenceBusy):
            oci_maintenance.sweep_staging(tmp_path, dry_run=False)
        with pytest.raises(WriterFenceBusy):
            mirror_reconcile.reconcile_state(tmp_path, "demo", writers_stopped=True)
        oci_maintenance.main(["--once", "--dry-run", "--staging"])
        assert part.exists() and staging.exists() and not part.with_suffix(".lock").exists()
    synced = []
    sync = oci_maintenance.durable_directory_sync

    def protected_sync(directory):
        assert not _capture_available(engine, key)
        synced.append(directory)
        sync(directory)

    monkeypatch.setattr(oci_maintenance, "durable_directory_sync", protected_sync)
    oci_maintenance.main(["--once", "--staging"])
    assert synced == [part.parent, staging.parent]
    assert not part.exists() and not staging.exists()
    assert _capture_available(engine, key)
