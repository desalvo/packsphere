"""Opt-in local PostgreSQL failover drill, two active disposable instances on loopback TCP.

Install PackSphere and put initdb, pg_ctl and pg_basebackup on PATH. Run
python tests/lab/postgres_failover.py --run as an unprivileged user.
The harness takes no DSN or PGDATA argument and listens only on 127.0.0.1.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import secrets
import socket
import subprocess
import tempfile
import threading
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from packsphere.db import Base, GlobalJob, ServerOption, session_factory
from packsphere.jobqueue import claim, enqueue, finish, lease_now, renew
from packsphere.queue_worker import lease_publication_guard
from packsphere.writer_fencing import WriterFenceBusy, coordinated_writer_lock


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def wait_until(predicate, description, timeout=30):
    end = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= end:
            raise TimeoutError(description)
        time.sleep(0.1)


def command(name, *args, passfile=None):
    require(name in {"initdb", "pg_ctl", "pg_basebackup"}, "Unknown PostgreSQL utility")
    exe = shutil.which(name)
    require(exe and os.path.isabs(exe), f"Missing absolute PATH entry for {name}")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    if passfile:
        env["PGPASSFILE"] = str(passfile)
    # All arguments are constants or paths inside a newly created private directory.
    subprocess.run(  # noqa: S603 - fixed PostgreSQL utilities, no shell and no supplied DSN
        [exe, *args], env=env, check=True, stdout=subprocess.DEVNULL, timeout=65
    )


class Instance:
    def __init__(self, root, name, port, password):
        self.home = root / name
        self.log = root / f"{name}.log"
        self.port = port
        url = URL.create(
            "postgresql+psycopg",
            username="lab",
            database="postgres",
            host="127.0.0.1",
            port=port,
            password=password,
            query={"connect_timeout": "4"},
        )
        self.engine = create_engine(url, connect_args={"options": "-cstatement_timeout=15000"})

    def configure(self, directives):
        with (self.home / "postgresql.conf").open("a", encoding="utf-8") as config:
            config.write("\n" + directives + "\n")

    def start(self):
        self.configure(f"""listen_addresses = '127.0.0.1'
unix_socket_directories = ''
port = {self.port}
wal_level = replica
wal_retrieve_retry_interval = '200ms'
hot_standby = on
""")
        try:
            command("pg_ctl", "-D", self.home, "-w", "-t", "30", "-l", self.log, "start")
        except subprocess.CalledProcessError:
            if self.log.exists():
                print(self.log.read_text()[-1500:])
            raise

    def close(self):
        self.engine.dispose()
        if (self.home / "postmaster.pid").exists():
            command("pg_ctl", "-D", self.home, "-m", "fast", "-w", "-t", "30", "stop")

    def scalar(self, sql, **params):
        with self.engine.connect() as conn:
            return conn.scalar(text(sql), params)


def seed(primary, standby, passfile):
    command(
        "pg_basebackup",
        "-D",
        standby.home,
        "-h",
        "127.0.0.1",
        "-p",
        str(primary.port),
        "-U",
        "lab",
        "-R",
        "-X",
        "stream",
        "-c",
        "fast",
        "-w",
        passfile=passfile,
    )
    standby.start()
    require(standby.scalar("SELECT pg_is_in_recovery()"), "Second node is not a standby")
    primary.configure("synchronous_standby_names = '*'\nsynchronous_commit = 'remote_apply'")
    command("pg_ctl", "-D", primary.home, "reload")
    wait_until(
        lambda: (
            primary.scalar("SELECT count(*) FROM pg_stat_replication WHERE state='streaming' AND sync_state='sync'")
            == 1
        ),
        "Standby never synchronized",
    )
    require(primary.scalar("SHOW synchronous_commit") == "remote_apply", "Synchronous replay unavailable")


def interrupt_stream(primary, standby):
    """Keep both servers up, detach WAL transport, then hold replay after reconnect."""
    auto = standby.home / "postgresql.auto.conf"
    original = auto.read_bytes()
    require(b"primary_conninfo" in original, "Missing private replication configuration")
    delayed = original + b"\nrecovery_min_apply_delay = '8s'\n"
    auto.write_bytes(delayed + b"primary_conninfo = ''\n")
    command("pg_ctl", "-D", standby.home, "reload")
    wait_until(
        lambda: (
            primary.scalar("SELECT count(*) FROM pg_stat_replication") == 0
            and standby.scalar("SELECT count(*) FROM pg_stat_wal_receiver") == 0
        ),
        "WAL stream did not disconnect",
        timeout=10,
    )
    require(standby.scalar("SHOW recovery_min_apply_delay") == "8s", "Apply delay unavailable")

    def submit():
        with session_factory(primary.engine)() as db:
            db.execute(text("SET LOCAL application_name = 'packsphere_lab_submit'"))
            db.execute(text("SET LOCAL statement_timeout = '35s'"))
            require(db.scalar(text("SHOW synchronous_commit")) == "remote_apply", "Missing synchronous commit setting")
            xid = db.scalar(text("SELECT pg_current_xact_id()::xid::text"))
            return enqueue(db, "mirror", {"lab": 1}), time.monotonic(), xid

    def blocked():
        return (
            primary.scalar("""SELECT count(*) FROM pg_stat_activity
            WHERE application_name = 'packsphere_lab_submit' AND wait_event = 'SyncRep'""")
            == 1
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        sent = time.monotonic()
        result = pool.submit(submit)
        try:
            wait_until(lambda: blocked() or result.done(), "No observed synchronous wait", timeout=8)
            require(not result.done() and blocked(), "Unexpected response while disconnected")
            require(standby.scalar("SELECT count(*) FROM global_jobs") == 0, "Disconnected replica saw the job")
            target = primary.scalar("SELECT pg_current_wal_flush_lsn()::text")
            auto.write_bytes(delayed)
            command("pg_ctl", "-D", standby.home, "reload")
            wait_until(
                lambda: standby.scalar(
                    """SELECT pg_last_wal_receive_lsn() >= CAST(:lsn AS pg_lsn)
                  AND pg_last_wal_replay_lsn() < CAST(:lsn AS pg_lsn)""",
                    lsn=target,
                ),
                "Replica did not receive WAL while delayed",
                timeout=10,
            )
            require(standby.scalar("SELECT count(*) FROM global_jobs") == 0, "Delayed replica exposed the job")
            require(not result.done() and blocked(), "Commit response returned before WAL replay")
            received = standby.scalar("SELECT pg_last_wal_receive_lsn()::text")
            replay_before = standby.scalar("SELECT pg_last_wal_replay_lsn()::text")
            checked = time.monotonic()
        finally:
            if auto.read_bytes() != original:
                auto.write_bytes(original)
                command("pg_ctl", "-D", standby.home, "reload")
        jid, acknowledged, xid = result.result(timeout=15)
        require(acknowledged > checked, "Premature transaction response")
        # No retry or grace period for the acknowledged transaction. A global flush
        # sample taken after SyncRep can include unrelated, later WAL records.
        replay_after = standby.scalar(
            """SELECT pg_last_wal_replay_lsn()::text FROM global_jobs
               WHERE id=:job AND status='queued' AND xmin::text=:xid
                 AND pg_last_wal_replay_lsn() > CAST(:before AS pg_lsn)""",
            job=jid,
            xid=xid,
            before=replay_before,
        )
        require(replay_after, "Acknowledged transaction absent or replay stalled on standby")
        require(
            primary.scalar("SELECT count(*) FROM global_jobs") == 1
            and standby.scalar("SELECT count(*) FROM global_jobs") == 1,
            "Duplicate enqueue during stream recovery",
        )
        return jid, {
            "method": "temporary primary_conninfo removal on live standby",
            "wal_sender_and_receiver_disconnected": True,
            "sync_rep_wait_before_reconnect": True,
            "wal_received_but_replay_delayed": True,
            "configured_recovery_min_apply_delay_seconds": 8,
            "sync_rep_wait_after_receive": True,
            "acknowledged_after_replay": True,
            "acknowledged_xid_verified": True,
            "primary_flush_lsn_while_waiting": target,
            "standby_receive_lsn_before_ack": received,
            "standby_replay_lsn_before_ack": replay_before,
            "standby_replay_lsn_after_ack": replay_after,
            "jobs_enqueued_once": 1,
            "submit_to_delayed_check_seconds": round(checked - sent, 3),
            "submit_to_ack_seconds": round(acknowledged - sent, 3),
        }


def check_direct_clients(primary):
    """Test two non-owner roles before starting replication on this disposable cluster."""
    import psycopg
    from psycopg import sql

    password = secrets.token_urlsafe(32)

    def connection(user):
        return psycopg.connect(
            host="127.0.0.1",
            port=primary.port,
            user=user,
            dbname="postgres",
            password=password,
            autocommit=True,
            connect_timeout=5,
        )

    with primary.engine.begin() as db:
        raw = db.connection.driver_connection
        for role in ("lab_v1", "lab_v2"):
            raw.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(password)))
        db.execute(text("CREATE TABLE direct_writes(generation INTEGER PRIMARY KEY)"))
        db.execute(text("GRANT INSERT ON direct_writes TO lab_v1"))

    with connection("lab_v1") as old:
        old.execute("INSERT INTO direct_writes VALUES (1)")

        def reject_stale():
            try:
                old.execute("INSERT INTO direct_writes VALUES (3)")
            except psycopg.errors.InsufficientPrivilege:
                return
            raise RuntimeError("Retired role retained direct database writes")

        with primary.engine.begin() as db:
            db.execute(text("REVOKE INSERT ON direct_writes FROM lab_v1"))
            db.execute(text("ALTER ROLE lab_v1 NOLOGIN"))
        reject_stale()
        with primary.engine.begin() as db:
            db.execute(text("GRANT INSERT ON direct_writes TO lab_v2"))
        with connection("lab_v2") as current:
            current.execute("INSERT INTO direct_writes VALUES (2)")
        reject_stale()
        try:
            with connection("lab_v1"):
                raise RuntimeError("Retired role reconnected")
        except psycopg.OperationalError as exc:
            require("not permitted to log in" in str(exc), "Unexpected login error")
    require(
        primary.scalar("SELECT array_agg(generation ORDER BY generation) FROM direct_writes") == [1, 2],
        "Unexpected direct database writes",
    )
    return {"stale_session_denied": True, "reconnect_denied": True, "replacement_inserted": True}


def drill(root):
    password = secrets.token_hex(24)
    secret_file = root / "bootstrap"
    secret_file.touch(mode=0o600)
    secret_file.write_text(password + "\n")
    passfile = root / "connections"
    passfile.touch(mode=0o600)
    passfile.write_text(f"127.0.0.1:*:*:lab:{password}\n")
    with socket.socket() as a, socket.socket() as b:
        a.bind(("127.0.0.1", 0))
        b.bind(("127.0.0.1", 0))
        primary = Instance(root, "primary", a.getsockname()[1], password)
        standby = Instance(root, "standby", b.getsockname()[1], password)
    with ExitStack() as stack:
        stack.callback(primary.close)
        command(
            "initdb",
            "-D",
            primary.home,
            "--no-locale",
            "-E",
            "UTF8",
            "-U",
            "lab",
            "--auth-local=trust",
            "--auth-host=scram-sha-256",
            "--pwfile",
            secret_file,
        )
        primary.start()
        Base.metadata.create_all(primary.engine)
        version = primary.scalar("SHOW server_version")
        direct_roles = check_direct_clients(primary)
        stack.callback(standby.close)
        seed(primary, standby, passfile)
        jid, interruption = interrupt_stream(primary, standby)
        with session_factory(primary.engine)() as db:
            queued = enqueue(db, "backup", {"lab": 2})
            # The next synchronous transaction necessarily follows the global
            # sample. Check the original upper bound too, before obtaining a lease.
            require(
                standby.scalar(
                    "SELECT pg_last_wal_replay_lsn() >= CAST(:lsn AS pg_lsn)",
                    lsn=interruption["primary_flush_lsn_while_waiting"],
                ),
                "Replica did not catch up through the sampled WAL position",
            )
            interruption["global_sample_replayed_before_claim"] = True
            first = claim(db, default_concurrency=1, lease_seconds=8)
            require(first.id == jid and first.attempts == 1, "Unexpected first lease")
            token, deadline = first.lease_token, first.lease_until
        require(
            standby.scalar("SELECT count(*) FROM global_jobs WHERE status='running' AND lease_token IS NOT NULL") == 1,
            "Running lease did not replicate",
        )
        require(
            standby.scalar("SELECT count(*) FROM global_jobs WHERE status='queued'") == 1,
            "Queued job did not replicate",
        )
        stopped = lost = False
        try:
            with coordinated_writer_lock(primary.engine, "packsphere-lab") as guard:
                guard()
                started = time.monotonic()
                command("pg_ctl", "-D", primary.home, "-m", "immediate", "-w", "-t", "30", "stop")
                require(not (primary.home / "postmaster.pid").exists(), "Disposable primary still running")
                stopped = True
                guard()
        except WriterFenceBusy:
            require(stopped, "Primary lock unavailable before crash")
            lost = True
        require(lost, "Writer session loss did not fence the old worker")
        command("pg_ctl", "-D", standby.home, "-w", "-t", "30", "promote")
        wait_until(lambda: not standby.scalar("SELECT pg_is_in_recovery()"), "Promotion failed")
        promoted = time.monotonic()
        factory = session_factory(standby.engine)
        with factory() as db:
            current = db.get(GlobalJob, jid)
            require(
                current.status == "running" and current.lease_token == token and current.lease_until == deadline,
                "Durable lease mismatch",
            )
            require(db.get(GlobalJob, queued).status == "queued", "Lost queued job")
            require(lease_now(db) < deadline, "Lease expired before the live-capacity check")
            require(claim(db, default_concurrency=1) is None, "Double admission under live lease")
            wait_until(lambda: lease_now(db) >= deadline, "Lease did not expire")
            successor = claim(db, default_concurrency=1)
            require(
                successor.id == jid and successor.attempts == 2 and successor.lease_token != token,
                "Invalid lease recovery",
            )
            replacement = successor.lease_token
            require(not renew(db, jid, token=token), "Old worker renewed")
            require(not finish(db, jid, token=token), "Old worker finished")
            stale = threading.Event()
            try:
                lease_publication_guard(factory, jid, token, stale)
            except RuntimeError as err:
                require("lease lost" in str(err) and stale.is_set(), "Unexpected publication error")
            else:
                raise RuntimeError("Stale worker allowed to publish")
            with coordinated_writer_lock(standby.engine, "packsphere-lab") as guard:
                guard()
                require(lease_publication_guard(factory, jid, replacement, threading.Event()), "New publisher rejected")
                require(finish(db, jid, token=replacement), "New worker could not finish")
            last = claim(db, default_concurrency=1)
            require(last.id == queued and last.attempts == 1, "Queue order or attempt count changed")
            require(finish(db, queued, token=last.lease_token), "Second job could not finish")
        require(
            standby.scalar("SELECT count(*) FROM global_jobs WHERE status='completed' AND lease_token IS NULL") == 2,
            "Invalid terminal queue state",
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            replacement = Instance(root, "replacement", sock.getsockname()[1], password)
        stack.callback(replacement.close)
        seed(standby, replacement, passfile)
        require(
            replacement.scalar("SELECT count(*) FROM global_jobs WHERE status='completed' AND lease_token IS NULL")
            == 2,
            "Fresh standby lost queue history",
        )
        with factory.begin() as db:
            db.add(ServerOption(key="max_concurrent_jobs", value=1))
        require(
            replacement.scalar("SELECT value FROM server_options WHERE key='max_concurrent_jobs'") == 1,
            "Post-reseed write absent on the replacement",
        )
        return {
            "stream_interruption": interruption,
            "fresh_standby": {
                "method": "pg_basebackup from promoted primary",
                "completed_jobs": 2,
                "new_setting_replayed": True,
                "replication": "remote_apply",
            },
            "result": "pass",
            "postgresql": version,
            "instances": 3,
            "max_concurrent_instances": 2,
            "hosts": 1,
            "transport": "loopback TCP",
            "replication": "remote_apply",
            "primary_stop": "immediate",
            "promotion": "manual",
            "stop_to_promoted_seconds": round(promoted - started, 3),
            "lease_seconds": 8,
            "jobs_preserved": 2,
            "jobs_completed": 2,
            "old_writer_session_fenced": lost,
            "stale_actions_denied": ["renew", "finish", "publish"],
            "direct_database_roles": direct_roles,
            "physical_fencing_tested": False,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run",
        action="store_true",
        required=True,
        help="Run local replication, failover and fresh standby checks in temporary directories",
    )
    parser.parse_args()
    require(os.geteuid() != 0, "Run the disposable PostgreSQL lab as an unprivileged user")
    # Ignore PG environment overrides even in libpq connections made by SQLAlchemy.
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    with tempfile.TemporaryDirectory(prefix="ps-failover-") as directory:
        root = Path(directory).resolve()
        result = drill(root)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
