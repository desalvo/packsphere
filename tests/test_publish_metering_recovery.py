"""Journal, pointer, ledger and outbox fault injection, also runnable on isolated PostgreSQL."""

from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import select
from metering_lab import isolated_metering_db
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from packsphere import repositories as repos
from packsphere.db import LedgerEvent, OutboxEvent, PendingRepositoryPublish, Tenant, User
from packsphere.publish_metering import PublishMeter, reconcile_publishes
from packsphere.usage_metering import record


@pytest.fixture
def meter_db(tmp_path):
    with isolated_metering_db(tmp_path) as engine:
        yield engine


@pytest.fixture
def lab(tmp_path, meter_db):
    engine = meter_db
    factory = sessionmaker(engine, expire_on_commit=False)
    import uuid

    slug = "meter-" + uuid.uuid4().hex
    with factory.begin() as db:
        user = User(username=slug, password_hash="fixture")
        db.add(user)
        db.flush()
        tenant = Tenant(slug=slug, owner_id=user.id)
        db.add(tenant)
        db.flush()
    (tmp_path / "demo.rpm").write_bytes(b"demo")
    repo = (tmp_path, tenant.id, "project", "rpm", "stable", "el9")
    base = tmp_path / "repositories" / str(tenant.id) / "project/rpm/stable/el9"
    with patch.object(repos, "_run", return_value=""):
        yield factory, repo, base


def publish(lab, *, failure=None):
    factory, repo, _ = lab
    with factory() as db:

        def success(result):
            assert db.get(PendingRepositoryPublish, result["generation"])
            record(db, repo[1], f"repository-publish:{repo[1]}:{result['generation']}", "publish_jobs", 1)
            if failure:
                db.flush()
                raise failure

        return repos.publish(*repo, [("demo.rpm", repo[0] / "demo.rpm")], meter=PublishMeter(db, repo[1], success))


def counts(lab):
    factory, repo, _ = lab
    with factory() as db:
        return tuple(
            len(db.scalars(select(model).filter_by(tenant_id=repo[1])).all())
            for model in (PendingRepositoryPublish, LedgerEvent, OutboxEvent)
        )


def test_recover_after_crash_before_commit(lab):
    factory, (root, *_), base = lab
    with pytest.raises(RuntimeError, match="crash"):
        publish(lab, failure=RuntimeError("crash"))
    assert counts(lab) == (1, 0, 0)
    with repos.repository_lock(base):
        assert reconcile_publishes(factory, root)["busy"] == 1
    assert reconcile_publishes(factory, root, dry_run=True)["activated"] == 1
    assert counts(lab) == (1, 0, 0)
    assert reconcile_publishes(factory, root)["activated"] == 1
    assert reconcile_publishes(factory, root)["activated"] == 0
    assert counts(lab) == (0, 1, 1)


def test_failed_pointer_swap_is_not_charged(lab):
    factory, (root, *_), _ = lab
    with patch.object(repos, "activate_generation", side_effect=OSError("before activation")):
        with pytest.raises(OSError):
            publish(lab)
    assert counts(lab) == (1, 0, 0)
    assert reconcile_publishes(factory, root)["not_activated"] == 1
    assert counts(lab) == (0, 0, 0)


def test_rollback_settles_success_without_billing_rollback(lab):
    factory, repo, base = lab
    previous = publish(lab)["generation"]
    result = publish(lab, failure=OperationalError("commit", None, OSError("down")))
    assert result["metering_pending"] and repos.current_generation(base) == result["generation"]
    assert counts(lab) == (1, 1, 1)
    with factory() as db:
        repos.rollback(*repo, previous, meter=PublishMeter(db, repo[1]))
    assert repos.current_generation(base) == previous
    assert counts(lab) == (0, 2, 2)


def test_corrupt_pending_generation_cannot_be_charged_or_superseded(lab):
    factory, (root, *_), base = lab
    with pytest.raises(RuntimeError):
        publish(lab, failure=RuntimeError())
    generation = repos.current_generation(base)
    (base / "generations" / generation / "Packages/demo.rpm").write_text("different")
    with pytest.raises(repos.PublishError):
        reconcile_publishes(factory, root)
    with pytest.raises(repos.PublishError):
        publish(lab)
    assert repos.current_generation(base) == generation and counts(lab) == (1, 0, 0)


def test_migration_idempotent(lab):
    factory, _, _ = lab
    migration = (Path(__file__).parents[1] / "migrations/0012_pending_repository_publishes.sql").read_text()
    with factory.begin() as db:
        PendingRepositoryPublish.__table__.drop(db.connection())
        for _ in range(2):
            db.connection().exec_driver_sql(migration)


def test_both_api_publish_routes_charge_only_successful_generation(client):
    from test_core import auth

    headers = auth(client)
    tenant = "/api/tenants/default"
    issued = client.post(
        tenant + "/credentials", headers=headers, json={"label": "meter", "scope": "publish", "lifetime_minutes": 30}
    )
    bearer = {"Authorization": "Bearer " + issued.json()["token"]}
    assert (
        client.post("/api/ci/default/artifacts/a.rpm", headers=bearer, files={"file": ("a.rpm", b"demo")}).status_code
        == 201
    )
    payload = dict(kind="rpm", project="demo", distribution="el9", artifact_names=["a.rpm"])
    for url, credentials in [("/api/ci/default/publish", bearer), (tenant + "/publish", headers)]:
        with patch.object(repos, "_run", side_effect=repos.PublishError("build failed")):
            assert client.post(url, headers=credentials, json=payload).status_code == 422
        with patch.object(repos, "_run", return_value=""):
            assert client.post(url, headers=credentials, json=payload).status_code == 201
    assert client.get(tenant + "/usage", headers=headers).json()["ledger_totals"]["publish_jobs"] == 2
    for key in ["storage-hour:1:2026122400", "repository-publish:1:example", "dav-download:one"]:
        assert (
            client.post(
                tenant + "/ledger",
                headers=headers,
                json=dict(event_key=key, kind="download_bytes", quantity=1, unit="bytes"),
            ).status_code
            == 422
        )
