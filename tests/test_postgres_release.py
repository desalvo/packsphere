"""Isolated PostgreSQL migration, lease reclaim and queue-boundary acceptance."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import uuid

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from packsphere.db import Base, GlobalJob
from packsphere import jobqueue as queue
from scripts.migrate_postgres import CHANGES, MIGRATIONS, upgrade


@pytest.fixture
def database():
    value = os.getenv("PACKSPHERE_TEST_POSTGRES_URL")
    if not value:
        pytest.skip("Set PACKSPHERE_TEST_POSTGRES_URL for the isolated migration and queue drill")
    url = make_url(value)
    assert url.get_backend_name() == "postgresql"
    name = "packsphere_release_" + uuid.uuid4().hex
    admin = create_engine(url)
    engine = create_engine(url.update_query_dict({"options": f"-csearch_path={name} -cstatement_timeout=15000"}))
    with admin.begin() as conn:
        conn.execute(CreateSchema(name))
    try:
        new = {key for tables in CHANGES.values() for key in tables}
        Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if t.name not in new])
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(DropSchema(name, cascade=True))
        admin.dispose()


def test_transactional_upgrade_history_and_drift(database, tmp_path):
    with Session(database) as db:
        job = queue.enqueue(db, "existing", {})
    before = inspect(database).get_table_names()
    assert upgrade(database) == list(CHANGES)
    assert inspect(database).get_table_names() == before
    directory = tmp_path / "migrations"
    shutil.copytree(MIGRATIONS, directory)
    (directory / list(CHANGES)[-1]).write_text("SELECT 1;")
    with pytest.raises(ValueError, match="Incompatible schema"):
        upgrade(database, apply=True, directory=directory)
    assert inspect(database).get_table_names() == before
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: upgrade(database, apply=True), range(2)))
        assert sorted(results, key=len) == [[], list(CHANGES)]
    assert upgrade(database) == []
    with pytest.raises(ValueError, match="history mismatch"):
        upgrade(database, apply=True, directory=directory)
    with Session(database) as db:
        assert db.get(GlobalJob, job).kind == "existing"


def test_queue_bounds_and_stale_owner_after_worker_loss(database):
    with database.begin() as conn:
        conn.exec_driver_sql(
            "ALTER TABLE global_jobs ALTER COLUMN kind TYPE VARCHAR(64), ALTER COLUMN payload TYPE VARCHAR(2000)"
        )
    with pytest.raises(ValueError, match="0010"):
        upgrade(database)
    with database.begin() as conn:
        conn.exec_driver_sql((Path(MIGRATIONS) / "0010_global_jobs_payload_contract.sql").read_text())
    with Session(database) as db:
        job = queue.enqueue(db, "x" * 80, "x" * 65534)
        assert len(db.get(GlobalJob, job).payload.encode()) == 65536
        for kind, payload in [("x" * 81, {}), ("x", "x" * 65535)]:
            with pytest.raises(ValueError):
                queue.enqueue(db, kind, payload)

    def claim(_):
        with Session(database) as worker:
            row = queue.claim(worker, default_concurrency=1)
            return row.lease_token if row else None

    with ThreadPoolExecutor(6) as pool:
        first = list(filter(None, pool.map(claim, range(6))))
        assert len(first) == 1
        with database.begin() as conn:
            conn.execute(
                text("UPDATE global_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id=:job"),
                {"job": job},
            )
        second = list(filter(None, pool.map(claim, range(6))))
        assert len(second) == 1 and first != second
    with Session(database) as db:
        assert not queue.finish(db, job, token=first[0])
        assert queue.finish(db, job, token=second[0])
        assert db.get(GlobalJob, job).attempts == 2
