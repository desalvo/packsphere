"""Private per-site services for the opt-in disaster recovery drill."""

import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time

import boto3
from botocore.exceptions import ClientError
import psycopg
from psycopg import sql
from sqlalchemy import text

from postgres_failover import Instance, command, require, wait_until
from packsphere.config import Settings

BUCKET = "ps-site-drill"


def reserve_ports(count):
    from contextlib import ExitStack

    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in range(count)]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return [sock.getsockname()[1] for sock in sockets]


class Site:
    def __init__(self, path, ports):
        self.home = Path(path)
        self.home.mkdir(mode=0o700)
        self.ports = ports
        self.password = secrets.token_urlsafe(32)
        self.pg = Instance(self.home, "db", ports[0], self.password)
        self.url = f"postgresql://lab@127.0.0.1:{ports[0]}/postgres"
        self.endpoint = f"http://127.0.0.1:{ports[1]}"
        self.config = self.home / "garage.toml"
        self.data = self.home / "stage" / "artifacts"
        self.server = None
        self.client = None
        self.jwt = secrets.token_urlsafe(48)
        self.garage_exe = shutil.which("garage")
        require(self.garage_exe and os.path.isabs(self.garage_exe), "Missing Garage on PATH")

    def garage(self, *args, check=True):
        return subprocess.run(  # noqa: S603 - private CLI with fixed commands and no shell
            [self.garage_exe, "-c", str(self.config), *args],
            check=check,
            capture_output=True,
            timeout=12,
            text=True,
        ).stdout

    def start(self):
        secret = self.home / "db-password"
        secret.write_text(self.password + "\n")
        command(
            "initdb",
            "-D",
            self.pg.home,
            "--no-locale",
            "-E",
            "UTF8",
            "-U",
            "lab",
            "--auth-local=trust",
            "--auth-host=scram-sha-256",
            "--pwfile",
            secret,
        )
        secret.unlink()
        self.pg.start()
        os.environ["PGPASSWORD"] = self.password
        self.system_id = self.pg.scalar("SELECT system_identifier FROM pg_control_system()")
        self.config.write_text(f'''metadata_dir = "{self.home}/meta"
data_dir = "{self.home}/store"
db_engine = "sqlite"
replication_factor = 1
rpc_bind_addr = "127.0.0.1:{self.ports[2]}"
rpc_public_addr = "127.0.0.1:{self.ports[2]}"
rpc_secret = "{secrets.token_hex(32)}"
[s3_api]
s3_region = "garage"
api_bind_addr = "127.0.0.1:{self.ports[1]}"
''')
        with (self.home / "garage.log").open("xb") as log:
            self.server = subprocess.Popen(  # noqa: S603 - only the owned temporary node
                [self.garage_exe, "-c", str(self.config), "server"],
                stdout=log,
                stderr=subprocess.STDOUT,
                env={k: v for k, v in os.environ.items() if not k.startswith("PG")},
            )

        def ready():
            require(self.server.poll() is None, "Garage exited")
            return "healthy" in self.garage("status", check=False).lower()

        wait_until(ready, "Garage did not start")
        self.node = self.garage("node", "id", "-q").split("@")[0]
        self.garage("layout", "assign", "-z", "lab", "-c", "1G", self.node)
        self.garage("layout", "apply", "--version", "1")
        key = self.garage("key", "create", "local")
        self.access, self.secret = (
            next(line.split(":", 1)[1].strip() for line in key.splitlines() if line.strip().startswith(name))
            for name in ("Key ID:", "Secret key:")
        )
        self.client = self.s3(self.access, self.secret)

    def s3(self, access, secret):
        return boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            region_name="garage",
            aws_access_key_id=access,
            aws_secret_access_key=secret,
        )

    def setup_bucket(self, profile):
        require(
            profile == {"bucket": BUCKET, "max_objects": 64, "website": False, "permissions": "RW"},
            "Unsupported native bucket profile",
        )
        self.garage("bucket", "create", BUCKET)
        self.garage("bucket", "set-quotas", "--max-objects", str(profile["max_objects"]), BUCKET)
        self.garage("bucket", "allow", "--read", "--write", BUCKET, "--key", "local")
        require(self.profile() == profile, "Garage bucket configuration differs")
        require(self.client.list_objects_v2(Bucket=BUCKET)["KeyCount"] == 0, "Destination bucket not empty")

    def profile(self):
        # Garage 2.1 exposes quotas, website and key ACLs through its own control plane.
        info = self.garage("bucket", "info", BUCKET)
        keys = re.findall(r"^([RWO]+)\s+(GK\w+)\s+(\w+)", info, re.M)
        require(len(keys) == 1 and keys[0][1:] == (self.access, "local"), "Unexpected bucket ACL")
        return {
            "bucket": re.search(r"Global alias:\s+(\S+)", info)[1],
            "max_objects": int(re.search(r"maximum number of objects:\s+(\d+)", info)[1]),
            "website": re.search(r"Website access:\s+(\w+)", info)[1] != "false",
            "permissions": keys[0][0],
        }

    def settings(self, config, admin=""):
        return Settings(
            database_url=self.url.replace("postgresql:", "postgresql+psycopg:"),
            storage_backend="s3",
            storage_root=str(self.data),
            s3_bucket=BUCKET,
            s3_endpoint_url=self.endpoint,
            s3_access_key=self.access,
            s3_secret_key=self.secret,
            s3_encryption="none",
            s3_region="garage",
            jwt_secret=self.jwt,
            bootstrap_password=admin,
            max_upload_bytes=config["max_upload_mib"] * 1024**2,
            public_base_url=config["public_url"],
        )

    def stop(self):
        if self.server and self.server.poll() is None:
            self.server.terminate()
            try:
                self.server.wait(timeout=12)
            except subprocess.TimeoutExpired:
                self.server.kill()
                self.server.wait(timeout=5)
        if self.client:
            self.client.close()
        self.pg.close()

    def lose(self):
        self.pg.engine.dispose()
        command("pg_ctl", "-D", self.pg.home, "-w", "-t", "30", "-m", "immediate", "stop")
        self.server.kill()
        self.server.wait(timeout=8)
        self.stop()
        self.home.rename(self.home.with_suffix(".offline"))
        require(not self.data.exists(), "Source POSIX data still online")
        for port in self.ports:
            with socket.socket() as check:
                require(check.connect_ex(("127.0.0.1", port)) != 0, "Retired endpoint available")


def reject_put(client):
    try:
        client.put_object(Bucket=BUCKET, Key="stale-write", Body=b"old")
    except ClientError as error:
        require(error.response["ResponseMetadata"]["HTTPStatusCode"] == 403, "Expected S3 denial")
        return
    raise RuntimeError("Retired S3 writer could still write")


def stop_external_writers(site, generation):
    # A separate process holds the descriptor across the freeze request. Advisory
    # locks alone cannot stop it. Terminate this process and wait for its exit.
    marker = site.data / "direct-client"
    writer = """import os,sys,time
with open(sys.argv[1],"ab",buffering=0) as f:
    while True:
        f.write(b"x")
        os.fsync(f.fileno())
        time.sleep(0.03)
"""
    with subprocess.Popen([sys.executable, "-I", "-c", writer, str(marker)]) as child:  # noqa: S603 - owned marker
        try:
            before = marker.stat().st_size if marker.exists() else 0
            wait_until(lambda: marker.exists() and marker.stat().st_size >= before + 2, "Direct POSIX writer failed")
        finally:
            child.terminate()
            child.wait(10)
    size = marker.stat().st_size
    time.sleep(0.1)
    require(marker.stat().st_size == size, "Direct POSIX writes continued")

    password = secrets.token_urlsafe(24)
    with site.pg.engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS direct_generation (gen int PRIMARY KEY)"))
        conn.connection.driver_connection.execute(
            sql.SQL("CREATE ROLE external_writer LOGIN PASSWORD {}").format(sql.Literal(password))
        )
        conn.execute(text("GRANT INSERT ON direct_generation TO external_writer"))
    login = dict(
        host="127.0.0.1",
        port=site.ports[0],
        dbname="postgres",
        user="external_writer",
        password=password,
        connect_timeout=3,
        autocommit=True,
    )
    with psycopg.connect(**login) as direct:
        direct.execute("INSERT INTO direct_generation VALUES (%s)", (generation,))
        with site.pg.engine.begin() as conn:
            conn.execute(text("REVOKE INSERT ON direct_generation FROM external_writer"))
            conn.execute(text("ALTER ROLE external_writer NOLOGIN"))
        try:
            direct.execute("INSERT INTO direct_generation VALUES (-1)")
        except psycopg.errors.InsufficientPrivilege:
            pass
        else:
            raise RuntimeError("Existing SQL session still writable")
    try:
        with psycopg.connect(**login):
            raise RuntimeError("Retired SQL login accepted")
    except psycopg.OperationalError:
        pass
    site.garage("bucket", "deny", "--write", BUCKET, "--key", "local")
    reject_put(site.client)
    return size
