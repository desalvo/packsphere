"""Managed sampling end-to-end on a real local DB; PG infrastructure is separate."""

from datetime import datetime, timedelta, timezone
import json
import threading
from unittest.mock import Mock, patch

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from packsphere import storage_metering as meter, storage_metering_worker as worker
from packsphere.db import Artifact, Base, LedgerEvent, OutboxEvent, Tenant, User

NOW = datetime(2026, 10, 23, 10, 35, tzinfo=timezone.utc)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "meter.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    root = tmp_path / "store"
    root.mkdir()
    with factory() as db:
        user = User(username="meter", password_hash="test-only")
        db.add(user)
        db.flush()
        for i in range(3):
            tenant = Tenant(slug="sample-" + str(i), owner_id=user.id)
            db.add(tenant)
            db.flush()
            db.add(Artifact(tenant_id=tenant.id, name="file", sha256="a" * 64, size=i + 10))
        db.commit()
    monkeypatch.setattr(meter, "lease_now", lambda db: NOW)
    yield factory, root, engine
    engine.dispose()


def counts(factory):
    with factory() as db:
        return tuple(db.scalar(select(func.count()).select_from(model)) for model in (LedgerEvent, OutboxEvent))


def test_managed_sampling_pages_replay_and_next_hour(setup, monkeypatch):
    factory, root, _ = setup
    first = meter.sample_current_hour(factory, root, limit=1)
    assert first["recorded"] == 3 and first["pages"] == 3
    assert first["hour_utc"] == "2026-10-23T10:00:00+00:00"
    assert first["approximate"] and not first["historical_backfill"]
    assert counts(factory) == (3, 3)
    with factory() as db:
        db.scalar(select(Artifact)).size = 500
        db.commit()
    again = meter.sample_current_hour(factory, root, limit=2)
    assert again["recorded"] == 0 and again["already_recorded"] == 3
    with factory() as db:
        assert db.scalar(select(LedgerEvent).order_by(LedgerEvent.id)).quantity == 10
    monkeypatch.setattr(meter, "lease_now", lambda db: NOW + timedelta(hours=1))
    assert meter.sample_current_hour(factory, root)["recorded"] == 3
    assert counts(factory) == (6, 6)


def test_dry_run_has_no_ledger_or_outbox_writes(setup):
    factory, root, _ = setup
    result = meter.sample_current_hour(factory, root, limit=1, dry_run=True)
    assert result["would_record"] == 3 and result["recorded"] == 0
    assert counts(factory) == (0, 0)


@pytest.mark.parametrize("damage", ["missing_pair", "wrong_payload", "wrong_metric", "wrong_tenant"])
def test_replay_does_not_silently_accept_corrupted_history(setup, damage):
    factory, root, _ = setup
    meter.sample_current_hour(factory, root)
    with factory() as db:
        ledger = db.scalar(select(LedgerEvent).order_by(LedgerEvent.id))
        event = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:" + ledger.event_key))
        if damage == "missing_pair":
            db.delete(event)
        elif damage == "wrong_payload":
            event.payload = "{}"
        elif damage == "wrong_metric":
            ledger.kind = "upload_bytes"
        else:
            event.tenant_id = 2
        db.commit()
    with pytest.raises(ValueError):
        meter.sample_current_hour(factory, root)
    assert counts(factory)[0] == 3


def test_failure_mid_batch_can_resume_without_double_count(setup):
    factory, root, _ = setup
    original = meter.storage_bytes

    def fail_second(db, path, tenant_id):
        if tenant_id == 2:
            raise OSError("injected inventory failure")
        return original(db, path, tenant_id)

    with patch.object(meter, "storage_bytes", side_effect=fail_second):
        with pytest.raises(OSError):
            meter.sample_current_hour(factory, root)
    assert counts(factory) == (1, 1)
    resumed = meter.sample_current_hour(factory, root)
    assert resumed["recorded"] == 2 and resumed["already_recorded"] == 1
    assert counts(factory) == (3, 3)


def test_clock_rollover_preserves_one_hour_per_complete_pass(setup, monkeypatch):
    factory, root, _ = setup
    moments = iter([NOW, NOW + timedelta(hours=1), NOW + timedelta(hours=1), NOW + timedelta(hours=1)])
    monkeypatch.setattr(meter, "lease_now", lambda db: next(moments))
    result = meter.sample_current_hour(factory, root, limit=1)
    assert result["recorded"] == 3
    with factory() as db:
        assert all(row.event_key.endswith("2026102310") for row in db.scalars(select(LedgerEvent)))


def test_tenant_watermark_excludes_concurrent_new_tenants(setup):
    factory, root, _ = setup
    original = meter.sample_hour

    def growing(*args, **kwargs):
        result = original(*args, **kwargs)
        with factory() as db:
            db.add(Tenant(slug="new-after-" + str(kwargs["after_tenant"]), owner_id=1))
            db.commit()
        return result

    with patch.object(meter, "sample_hour", side_effect=growing):
        result = meter.sample_current_hour(factory, root, limit=1)
    assert result["through_tenant"] == 3
    assert result["scanned"] == 3 and counts(factory) == (3, 3)


def test_tenant_lock_precedes_observation(setup):
    factory, root, _ = setup
    acquired = set()
    original = meter.storage_bytes

    def observed(db, path, tenant_id):
        assert tenant_id in acquired
        return original(db, path, tenant_id)

    with (
        patch.object(meter, "lock_tenant", side_effect=lambda db, tid: acquired.add(tid)),
        patch.object(meter, "storage_bytes", side_effect=observed),
    ):
        assert meter.sample_current_hour(factory, root)["recorded"] == 3


@pytest.mark.parametrize("limit", [0, True, 10001])
def test_invalid_page_limits(setup, limit):
    factory, root, _ = setup
    with factory() as db:
        with pytest.raises(ValueError, match="page"):
            meter.sample_hour(db, root, NOW, limit=limit)
    assert counts(factory) == (0, 0)


def test_missing_and_symlink_storage_root_fail_closed(setup, tmp_path):
    factory, root, _ = setup
    with pytest.raises(ValueError, match="root"):
        meter.sample_current_hour(factory, tmp_path / "absent")
    link = tmp_path / "alias"
    link.symlink_to(root)
    with pytest.raises(ValueError, match="root"):
        meter.sample_current_hour(factory, link)
    assert counts(factory) == (0, 0)


def test_worker_oneshot_and_graceful_stop(setup):
    factory, root, _ = setup
    stop = threading.Event()
    values = []

    def finish(value):
        values.append(value)
        stop.set()

    assert worker.run_loop(factory, root, stop=stop, on_result=finish) == 1
    assert len(values) == 1 and values[0]["recorded"] == 3
    assert worker.run_loop(factory, root, once=True) == 1
    assert counts(factory) == (3, 3)


def test_worker_error_retry_and_one_shot_failure(setup):
    factory, root, _ = setup
    stop = threading.Event()
    errors = []

    def error(exc):
        errors.append(exc)
        stop.set()

    with patch.object(worker, "sample_current_hour", side_effect=ValueError("injected")):
        assert worker.run_loop(factory, root, stop=stop, on_error=error) == 0
        with pytest.raises(ValueError):
            worker.run_loop(factory, root, once=True)
    assert len(errors) == 1


def test_worker_fencing_wraps_the_entire_sampling_pass(setup):
    factory, root, _ = setup
    from contextlib import contextmanager

    events = []

    @contextmanager
    def guard(engine, resource):
        events.append("enter")
        yield lambda: events.append("check")
        events.append("exit")

    with patch.object(worker, "coordinated_writer_lock", side_effect=guard):
        assert worker.run_loop(factory, root, once=True, fencing_engine=object(), fencing_resource="capture") == 1
    assert events == ["enter", "check", "check", "exit"]


def test_cli_default_observes_current_hour_without_history_backfill(setup, monkeypatch, capsys):
    factory, root, engine = setup
    monkeypatch.setattr(meter, "Settings", lambda: type("S", (), {"storage_root": str(root)})())
    monkeypatch.setattr(meter, "make_engine", lambda settings: engine)
    monkeypatch.setattr(meter, "session_factory", lambda value: factory)
    assert meter.main(["--dry-run", "--limit", "1"]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["hour_utc"].startswith("2026-10-23T10:")
    assert value["would_record"] == 3 and counts(factory) == (0, 0)
    with pytest.raises(SystemExit) as exc:
        meter.main(["--hour", "2020-01-01T00:00:00Z"])
    assert exc.value.code == 2


def test_worker_cli_disposes_engine_and_restores_handlers(setup, monkeypatch):
    factory, root, engine = setup
    original = {sig: worker.signal.getsignal(sig) for sig in (worker.signal.SIGTERM, worker.signal.SIGINT)}
    monkeypatch.delenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", raising=False)
    monkeypatch.setattr(worker, "Settings", lambda: type("S", (), {"storage_root": str(root)})())
    disposable = Mock(wraps=engine)
    monkeypatch.setattr(worker, "make_engine", lambda settings: disposable)
    monkeypatch.setattr(worker, "session_factory", lambda value: factory)
    assert worker.main(["--once"]) == 0
    disposable.dispose.assert_called_once()
    for sig, handler in original.items():
        assert worker.signal.getsignal(sig) is handler


def test_deployment_artifacts_are_opt_in_and_read_only():
    from pathlib import Path
    import yaml

    root = Path(__file__).resolve().parents[1]
    compose = yaml.safe_load((root / "docker-compose.yml").read_text())
    service = compose["services"]["storage-metering"]
    assert service["profiles"] == ["metering"]
    assert any(value.endswith(":ro") for value in service["volumes"])
    assert service["command"][0] == "packsphere-storage-metering-worker"
    cron = yaml.safe_load((root / "deploy/storage-metering-cronjob.yaml").read_text())
    assert cron["spec"]["suspend"] is True
    assert cron["spec"]["concurrencyPolicy"] == "Forbid"
    container = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]
    assert container["volumeMounts"][0]["readOnly"] is True
    assert "--once" in container["command"]
    native = (root / "packaging/packsphere-storage-metering.service").read_text()
    assert "ProtectSystem=strict" in native
    assert "/opt/packsphere/venv/bin/packsphere-storage-metering-worker" in native
    assert "packaging/packsphere-storage-metering.service" in (root / "packaging/build.sh").read_text()
