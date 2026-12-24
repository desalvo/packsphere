"""PackSphere failover assertions for an isolated, loopback-only packsphere_lab.

The caller owns network isolation, power-off confirmation and promotion. Call
verify_takeover only after confirming the old node is fenced. This module tests
the queue and authorization to publish, without running a real publication.
"""

import json
import threading

from packsphere.db import AuditRecord, Base, GlobalJob, ServerOption, session_factory
from packsphere.jobqueue import claim, enqueue_in_transaction, finish, lease_now, renew
from packsphere.queue_worker import lease_publication_guard
from sqlalchemy import select, text

LEASE_SECONDS = 180
FIRST = {"lab": "vm-failover", "ordinal": 1}
SECOND = {"lab": "vm-failover", "ordinal": 2}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def _factory(engine, *, standby):
    u = engine.url
    require(
        u.get_backend_name() == "postgresql"
        and u.host in {"127.0.0.1", "::1"}
        and u.database == "packsphere_lab"
        and u.port is not None
        and not set(u.query).intersection({"service", "host", "hostaddr", "dbname", "port"}),
        "Expected an explicit loopback port and the disposable packsphere_lab database",
    )
    with engine.connect() as conn:
        info = conn.connection.driver_connection.info
        require(
            info.host in ("127.0.0.1", "::1") and info.hostaddr in ("127.0.0.1", "::1"),
            "Lab connections must stay on loopback",
        )
        dbname, recovery = conn.execute(text("SELECT current_database(), pg_is_in_recovery()")).one()
        require(
            dbname == "packsphere_lab" and recovery is standby,
            "Wrong lab database or recovery state",
        )
    return session_factory(engine)


def initialize(primary):
    factory = _factory(primary, standby=False)
    Base.metadata.create_all(primary)
    with factory.begin() as db:
        require(
            db.scalar(select(GlobalJob.id).limit(1)) is None,
            "Refusing a nonempty queue",
        )
        require(
            db.get(ServerOption, "max_concurrent_jobs") is None,
            "Unexpected admission override",
        )
        jid = enqueue_in_transaction(db, "mirror", FIRST)
        queued = enqueue_in_transaction(db, "backup", SECOND)
    with factory() as db:
        first = claim(db, default_concurrency=1, lease_seconds=LEASE_SECONDS)
        require(
            first and first.id == jid and first.attempts == 1 and first.lease_token,
            "Initial claim failed",
        )
        return jid, first.lease_token, queued


def _check_jobs(db, jid, token, queued):
    jobs = list(db.scalars(select(GlobalJob).order_by(GlobalJob.id)))
    require([j.id for j in jobs] == [jid, queued], "Missing or unexpected job")
    first, second = jobs
    require(
        first.kind == "mirror" and json.loads(first.payload) == FIRST,
        "Incorrect first payload",
    )
    require(
        second.kind == "backup" and json.loads(second.payload) == SECOND,
        "Incorrect second payload",
    )
    require(
        first.status == "running" and first.lease_token == token and first.attempts == 1,
        "Running job changed",
    )
    require(
        second.status == "queued" and second.attempts == 0 and second.lease_token is None,
        "Queued job changed",
    )
    require(
        first.lease_until and first.lease_until > lease_now(db),
        "Original lease expired before the admission check",
    )


def verify_replication(standby, jid, token, queued):
    with _factory(standby, standby=True)() as db:
        _check_jobs(db, jid, token, queued)
        lsn = db.scalar(text("SELECT pg_last_wal_replay_lsn()::text"))
        require(lsn, "Missing replay LSN")
        return {
            "jobs_replicated": 2,
            "running_id": jid,
            "queued_id": queued,
            "replay_lsn": lsn,
        }


def verify_takeover(promoted, jid, token, queued):
    """Call only after fencing and promotion. Backdate this test lease to avoid a 3-minute wait."""
    factory = _factory(promoted, standby=False)
    with factory() as db:
        _check_jobs(db, jid, token, queued)
        require(
            claim(db, default_concurrency=1) is None,
            "Concurrent admission despite live lease",
        )
    with factory.begin() as db:
        result = db.execute(
            text("""
            UPDATE global_jobs SET lease_until = clock_timestamp() - interval '1 second'
            WHERE id = :job AND lease_token = :token AND kind = 'mirror'
              AND status = 'running' AND attempts = 1 AND lease_until > clock_timestamp()
        """),
            {"job": jid, "token": token},
        )
        require(result.rowcount == 1, "Cannot expire the expected lab lease")
    with factory() as db:
        replacement = claim(db, default_concurrency=1, lease_seconds=LEASE_SECONDS)
        require(
            replacement and replacement.id == jid and replacement.attempts == 2,
            "Wrong lease recovery",
        )
        fresh = replacement.lease_token
        require(fresh and fresh != token, "Lease generation did not change")
        require(not renew(db, jid, token=token), "Stale renewal allowed")
        require(not finish(db, jid, token=token), "Stale completion allowed")
        stale = threading.Event()
        try:
            lease_publication_guard(factory, jid, token, stale)
        except RuntimeError as err:
            require(
                stale.is_set() and "lease lost" in str(err),
                "Unexpected publication error",
            )
        else:
            raise RuntimeError("Publication allowed with stale lease")
        require(
            lease_publication_guard(factory, jid, fresh, threading.Event()),
            "New publisher rejected",
        )
        require(finish(db, jid, token=fresh), "New owner cannot finish")
        require(not finish(db, jid, token=fresh), "First job completed twice")
        last = claim(db, default_concurrency=1, lease_seconds=LEASE_SECONDS)
        require(
            last and last.id == queued and last.attempts == 1,
            "Second job was lost or reordered",
        )
        require(finish(db, queued, token=last.lease_token), "Second job cannot finish")
    with factory() as db:
        jobs = list(db.scalars(select(GlobalJob).order_by(GlobalJob.id)))
        require(
            [(j.id, j.attempts) for j in jobs] == [(jid, 2), (queued, 1)],
            "Unexpected job count or attempts",
        )
        require(
            all(j.status == "completed" and j.lease_token is None and j.lease_until is None for j in jobs),
            "Final queue is inconsistent",
        )
        audit = db.execute(
            select(AuditRecord.action, AuditRecord.resource)
            .where(AuditRecord.action.like("queue.%"))
            .order_by(AuditRecord.id)
        ).all()
        expected = [
            ("queue.claim", f"/queue/{jid}/attempt/1"),
            ("queue.expired", f"/queue/{jid}/attempt/1"),
            ("queue.claim", f"/queue/{jid}/attempt/2"),
            ("queue.completed", f"/queue/{jid}/attempt/2"),
            ("queue.claim", f"/queue/{queued}/attempt/1"),
            ("queue.completed", f"/queue/{queued}/attempt/1"),
        ]
        require(
            audit == expected,
            "Expected exactly one completion per job and one recovered lease",
        )
    return {
        "jobs_preserved": 2,
        "jobs_completed": 2,
        "attempts": [2, 1],
        "live_lease_blocked_admission": True,
        "lease_seconds": LEASE_SECONDS,
        "artificial_expiry": True,
        "expiry_method": "Scoped SQL backdate after promotion and live lease check",
        "replacement_lease_distinct": True,
        "stale_actions_denied": ["renew", "finish", "publication_guard"],
        "new_publication_guard_passed": True,
        "publication_performed": False,
        "duplicate_finish_denied": True,
        "audit_events_verified": len(audit),
    }
