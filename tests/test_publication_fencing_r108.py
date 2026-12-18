"""r108: resource-scoped transaction fencing even between separate jobs."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import pytest
from packsphere.publication_barrier import mirror_publication_barrier, PublicationLeaseLost
from packsphere.mirror_fencing import mirror_lock_key


class DB:
    bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

    def __init__(self):
        self.actions = []
        self.job = SimpleNamespace(
            status="running", lease_token="token", lease_until=datetime.now(timezone.utc) + timedelta(minutes=5)
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, statement, params=None):
        self.actions.append((str(statement), params))

    def scalar(self, query):
        return self.job

    def refresh(self, job):
        self.actions.append(("refresh", None))

    def commit(self):
        self.actions.append(("commit", None))

    def rollback(self):
        self.actions.append(("rollback", None))


def test_same_mirror_has_same_transaction_lock():
    dbs = []

    def factory():
        db = DB()
        dbs.append(db)
        return db

    for job in (11, 12):
        with mirror_publication_barrier(factory, job, "token", "mirror-one"):
            pass
    assert [db.actions[0][1]["key"] for db in dbs] == [mirror_lock_key("publication:mirror-one")] * 2
    assert all(db.actions[-1][0] == "commit" for db in dbs)


def test_different_mirrors_have_different_locks():
    dbs = []

    def factory():
        db = DB()
        dbs.append(db)
        return db

    with mirror_publication_barrier(factory, 1, "token", "a"):
        pass
    with mirror_publication_barrier(factory, 2, "token", "b"):
        pass
    assert dbs[0].actions[0][1]["key"] != dbs[1].actions[0][1]["key"]


def test_lock_is_acquired_before_job_lease_check():
    db = DB()
    db.job.status = "queued"
    with pytest.raises(PublicationLeaseLost):
        with mirror_publication_barrier(lambda: db, 1, "token", "a"):
            pass
    assert "pg_advisory_xact_lock" in db.actions[0][0]
    assert db.actions[-1][0] == "rollback"


@pytest.mark.parametrize("name", ["", "a" * 256, 12])
def test_bad_resource_identity_is_fail_closed(name):
    db = DB()
    with pytest.raises(PublicationLeaseLost):
        with mirror_publication_barrier(lambda: db, 1, "token", name):
            pass
    assert db.actions == [("rollback", None)]
