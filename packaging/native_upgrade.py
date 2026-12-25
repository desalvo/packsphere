"""Probe the installed API and check that all phases of an offline native upgrade ran."""

import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import subprocess
import sys
import time

PHASES = ("install", "upgrade", "rollback", "reupgrade")
CLIENTS = {"deb": ("ubuntu", "debian"), "rpm": ("rocky9", "rocky10")}
RELEASES = {"ubuntu": r"24\.04", "debian": r"13", "rocky9": r"9(?:\.[0-9]+)?", "rocky10": r"10\.2"}
DATA = b"PackSphere private release fixture\n"
MARKER = "PACKSPHERE_UPGRADE_JSON="


def require(condition, label):
    if not condition:
        raise ValueError(label)


def exercise(port, settings, revision, version, seed):
    def request(path, status, *, value=None, token=None):
        headers = {}
        if token:
            headers["Authorization"] = "Bearer " + token
        if isinstance(value, dict):
            headers["Content-Type"] = "application/json"
            value = json.dumps(value).encode()
        elif isinstance(value, bytes):
            headers["Content-Type"] = "multipart/form-data; boundary=lab-boundary"
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("GET" if value is None else "POST", path, value, headers)
            response = conn.getresponse()
            body = response.read()
            require(response.status == status, f"{path} returned {response.status}, expected {status}")
            return body
        finally:
            conn.close()

    health = json.loads(request("/healthz", 200))
    require(health["revision"] == revision and health["version"] == version, "Incorrect running release")
    if int(revision) >= 329:
        require(json.loads(request("/api/info", 200)).get("release_channel") == ("stable" if int(revision) >= 333 else "rc"), "Wrong release channel")
    credentials = {
        "username": settings["PACKSPHERE_BOOTSTRAP_USER"],
        "password": settings["PACKSPHERE_BOOTSTRAP_PASSWORD"],
    }
    token = json.loads(request("/api/login", 200, value=credentials))["access_token"]
    if seed:
        request("/api/tenants", 201, value={"slug": "upgrade", "quota_bytes": 100000}, token=token)
        payload = (
            b'--lab-boundary\r\nContent-Disposition: form-data; name="file"; filename="proof"\r\n'
            b"Content-Type: application/octet-stream\r\n\r\n" + DATA + b"\r\n--lab-boundary--\r\n"
        )
        request("/api/tenants/upgrade/artifacts/proof", 201, value=payload, token=token)
    tenants = json.loads(request("/api/tenants", 200, token=token))
    require(any(t["slug"] == "upgrade" and t["quota_bytes"] == 100000 for t in tenants), "Lost tenant or quota")
    request("/files/upgrade/proof", 401)
    require(request("/files/upgrade/proof", 200, token=token) == DATA, "Private file lost or modified")


def run_server(command, cwd, settings, revision, version, seed, *, identity=None):
    port = int(settings["PACKSPHERE_PORT"])
    with subprocess.Popen(  # noqa: S603 - fixed packaged launcher, no shell
        command, cwd=cwd, env={**os.environ, **settings}, stdout=subprocess.DEVNULL, **(identity or {})
    ) as proc:
        try:
            for _ in range(180):
                require(proc.poll() is None, "Installed application exited before readiness")
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                try:
                    conn.request("GET", "/readyz")
                    if conn.getresponse().status == 200:
                        break
                except (OSError, http.client.HTTPException):
                    pass
                finally:
                    conn.close()
                time.sleep(0.5)
            else:
                raise RuntimeError("Readiness timeout")
            exercise(port, settings, revision, version, seed)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise


def verify_schema(tables, revision):
    # The sandbox and SFTP were both introduced in r328 and survive an r329 rollback to r328.
    require(int(revision) >= 327, "Unsupported baseline")
    require({"users", "tenants", "artifacts"} <= tables, "Missing application tables")
    require(("sandbox_events" in tables) == (int(revision) >= 328), "Schema revision mismatch")


def check(phase, revision, client, release, version):
    require(
        Path("/.dockerenv").is_file() and Path("/repo").is_dir() and os.geteuid() == 0, "Disposable client required"
    )
    state = Path("/var/lib/packsphere")
    config = Path("/etc/packsphere/packsphere.env")
    proof = Path("/var/lib/upgrade-proof")
    if phase == "install":
        state.mkdir(mode=0o700)
        os.chown(state, 65534, 65534)
        config.parent.mkdir(mode=0o700)
        values = {
            "PACKSPHERE_HOST": "127.0.0.1",
            "PACKSPHERE_PORT": "18473",
            "PACKSPHERE_DATABASE_URL": "sqlite:////var/lib/packsphere/site.db",
            "PACKSPHERE_STORAGE_ROOT": "/var/lib/packsphere/storage",
            "PACKSPHERE_BOOTSTRAP_USER": "upgrade-admin",
            "PACKSPHERE_BOOTSTRAP_PASSWORD": secrets.token_hex(24),
            "PACKSPHERE_JWT_SECRET": secrets.token_hex(48),
        }
        with config.open("x") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.writelines(f"{k}={v}\n" for k, v in values.items())
        proof.write_bytes(hashlib.sha256(config.read_bytes()).digest())
    attrs = config.lstat()
    require(stat.S_ISREG(attrs.st_mode) and stat.S_IMODE(attrs.st_mode) == 0o600 and attrs.st_uid == 0, "Unsafe config")
    require(hashlib.sha256(config.read_bytes()).digest() == proof.read_bytes(), "Configuration or secrets changed")
    values = dict(line.split("=", 1) for line in config.read_text().splitlines())
    run_server(
        ["/usr/bin/packsphere"],
        state,
        values,
        revision,
        version,
        phase == "install",
        identity={"user": 65534, "group": 65534, "extra_groups": []},
    )
    with sqlite3.connect("file:/var/lib/packsphere/site.db?mode=ro", uri=True) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Database integrity failure")
        tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        verify_schema(tables, revision)
    print(MARKER + json.dumps(dict(client=client, release=release, revision=revision, phase=phase)))


def report(fmt, work, baseline, head, revision, destination, old="327"):
    require(
        old in ("327", "328", "329", "330", "331", "332")
        and int(revision) > int(old)
        and baseline != head
        and all(re.fullmatch("[0-9a-f]{40}", s) for s in (baseline, head)),
        "Invalid upgrade commits",
    )
    clients = {}
    for client in CLIENTS[fmt]:
        logs = (Path(work) / (client + ".log")).read_text().splitlines()
        records = [json.loads(line[len(MARKER) :]) for line in logs if line.startswith(MARKER)]
        require(
            all(isinstance(r, dict) and set(r) == {"client", "phase", "revision", "release"} for r in records),
            "Unexpected report fields",
        )
        require([r["phase"] for r in records] == list(PHASES), "Missing or out-of-order upgrade phases")
        require([r["revision"] for r in records] == [old, revision, old, revision], "Wrong package revision")
        require(
            all(r["client"] == client and r["release"] == records[0]["release"] for r in records), "Unexpected client"
        )
        require(re.fullmatch(RELEASES[client], records[0]["release"]), "Unexpected system release")
        clients[client] = records
    result = dict(
        source_sha=head,
        run_id=os.getenv("GITHUB_RUN_ID"),
        baseline_sha=baseline,
        format=fmt,
        clients=clients,
        database="SQLite",
        tests=[
            "signed repository",
            "installed revision",
            "private download",
            "quota",
            "login",
            "configuration and secrets",
            "offline rollback snapshot",
            "schema and integrity",
            "re-upgrade",
        ],
    )
    if artifact := os.getenv("PACKSPHERE_TEST_PACKAGE"):
        paths = {"packsphere-" + fmt: Path(artifact)}
        if fmt == "deb":
            paths["packsphere-debian13"] = Path(os.environ["RUNNER_TEMP"]) / "packsphere-debian13.deb"
        result["packages"] = {}
        for folder, path in paths.items():
            with path.open("rb") as f:
                result["packages"][folder] = hashlib.file_digest(f, "sha256").hexdigest()
    with Path(destination).open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check(*sys.argv[2:])
    elif sys.argv[1] == "report":
        report(*sys.argv[2:])
    else:
        raise SystemExit(2)
