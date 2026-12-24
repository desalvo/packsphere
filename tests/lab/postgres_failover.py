"""Opt-in local PostgreSQL failover drill, two disposable instances on loopback TCP.

Install PackSphere and put initdb, pg_ctl and pg_basebackup on PATH. Run
python tests/lab/postgres_failover.py --run as an unprivileged user.
The harness takes no DSN or PGDATA argument and listens only on 127.0.0.1.
"""

import argparse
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

from packsphere.db import Base, GlobalJob, session_factory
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

    def scalar(self, sql):
        with self.engine.connect() as conn:
            return conn.scalar(text(sql))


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
        stack.callback(standby.close)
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
        with session_factory(primary.engine)() as db:
            jid = enqueue(db, "mirror", {"lab": 1})
            queued = enqueue(db, "backup", {"lab": 2})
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
        return {
            "result": "pass",
            "postgresql": version,
            "instances": 2,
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
            "physical_fencing_tested": False,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run", action="store_true", required=True, help="Start and destroy two temporary local databases"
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
