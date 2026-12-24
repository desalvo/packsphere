"""Rehearse A -> B -> rebuilt A using disposable loopback sites and an offline vault."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import tempfile
import time

from fastapi.testclient import TestClient
from postgres_failover import require
from site_fixture import BUCKET, Site, reject_put, reserve_ports, stop_external_writers

from packsphere import coordinated_capture, offline_bundle, postgres_online_backup, recovery_set, s3_recovery
from packsphere.app import create_app
from packsphere.production_gates import evaluate
from packsphere.writer_fencing import WriterFenceBusy, coordinated_writer_lock


RTO_BUDGET = 180
CHECKS = ("consistent_capture", "postgres_restore", "s3_restore", "config_restore", "reentry_test")


def configure(site, admin, config, samples, previous=None):
    """Read all accepted writes before admitting the next generation."""
    with TestClient(create_app(site.settings(config, admin if previous is None else ""))) as app:
        require(app.get("/readyz").status_code == 200, "Readiness failed")
        if previous is not None:
            old_session, publisher = previous
            require(app.get("/api/me", headers=old_session).status_code == 401, "Old session accepted")
            stale = app.post("/v2/default/image/blobs/uploads/", headers=publisher)
            require(stale.status_code == 401, "Revoked publisher accepted")
        login = app.post("/api/login", json={"username": "admin", "password": admin})
        require(login.status_code == 200, "Restored user cannot log in")
        hdr = {"Authorization": "Bearer " + login.json()["access_token"]}
        cred = app.post(
            "/api/tenants/default/credentials",
            headers=hdr,
            json={"label": "site", "scope": "publish", "lifetime_minutes": 15},
        )
        require(cred.status_code == 201, "Registry credential creation failed")
        token = {"Authorization": "Bearer " + cred.json()["token"]}

        def verify(name, content, layer):
            sha = "sha256:" + hashlib.sha256(layer).hexdigest()
            for path, h, expected in [
                (f"/files/default/{name}", hdr, content),
                ("/v2/default/image/blobs/" + sha, token, layer),
            ]:
                response = app.get(path, headers=h)
                require(response.status_code == 200 and response.content == expected, "Application read differs")

        recovered = 0
        for sample in samples:
            verify(*sample)
            recovered += 2
        name = f"generation-{len(samples) + 1}.bin"
        content, layer = secrets.token_bytes(20000), secrets.token_bytes(26000)
        file = app.post(f"/api/tenants/default/artifacts/{name}", headers=hdr, files={"file": (name, content)})
        require(file.status_code == 201, "Failed to commit file")
        sha = "sha256:" + hashlib.sha256(layer).hexdigest()
        blob = app.post("/v2/default/image/blobs/uploads/?digest=" + sha, headers=token, content=layer)
        require(blob.status_code == 201, "Failed to commit OCI blob")
        verify(name, content, layer)
        samples.append((name, content, layer))
        revoke = app.delete(f"/api/tenants/default/credentials/{cred.json()['id']}", headers=hdr)
        require(revoke.status_code == 200 and revoke.json()["revoked"], "Publisher revocation failed")
    return (hdr, token), recovered


def private(path, value):
    with path.open("x") as f:
        os.chmod(path, 0o600)
        f.write(value)
    return path


def verify_set(vault, key):
    args = (vault / "recovery-set.json", vault / "database-posix.bundle", vault / "s3-objects")
    result = recovery_set.verify(*args, hmac_key_file=key, require_authentication=True)
    require(result["verified"] and result["s3_objects"] > 0, "Invalid authenticated recovery set")


def capture(site, vault, witness, gen, config, key, passphrase):
    profile = site.profile()
    size = stop_external_writers(site, gen)
    frozen = {**profile, "permissions": "R"}
    require(site.profile() == frozen, "Garage ACL still writable")
    resource = os.environ["PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE"]
    # Independent monotonically increasing control record. It survives the lost site.
    current = int(witness.read_text())
    require(gen == current + 1, "Stale freeze generation")
    witness.write_text(str(gen))
    checks = 0

    def observe():
        nonlocal checks
        checks += 1
        require((site.data / "direct-client").stat().st_size == size, "External POSIX writer active")
        require(site.server.poll() is None, "S3 node unavailable")
        require(
            site.pg.scalar("""SELECT NOT rolcanlogin AND NOT has_table_privilege(
                'external_writer','direct_generation','INSERT') FROM pg_roles WHERE rolname='external_writer'"""),
            "SQL writer no longer fenced",
        )
        return int(witness.read_text())

    dump = site.home / "db.dump"
    require(observe() == gen, "Bad initial generation")
    require(postgres_online_backup.create(dump, database_url=site.url)["complete"], "Dump failed")
    public = private(site.home / "config.json", json.dumps(config))
    # This profile uses Garage-native settings. It never asserts AWS control-plane capabilities.
    protected = private(
        site.home / "protected.json",
        json.dumps({"garage": json.dumps(profile), "generation": str(gen), "jwt_secret": site.jwt}),
    )
    tested = False

    def under_lock():
        nonlocal tested
        if not tested:
            try:
                with coordinated_writer_lock(site.pg.engine, resource):
                    raise RuntimeError("Cooperative writer entered under freeze")
            except WriterFenceBusy:
                tested = True
        return observe()

    result = coordinated_capture.capture(
        dump,
        site.data,
        site.client,
        BUCKET,
        vault,
        freeze_assertion=under_lock,
        expected_freeze_token=gen,
        configuration=public,
        secrets=protected,
        secrets_passphrase_file=passphrase,
        capture_bucket_configuration=False,
        distributed_lock_engine=site.pg.engine,
        distributed_lock_resource=resource,
        require_distributed_lock=True,
        verify_local_sources=True,
        attestation_hmac_key_file=key,
    )
    require(result["complete"] and tested and observe() == gen, "Capture did not complete under freeze")
    require(site.profile() == frozen, "Garage ACL drift")
    reject_put(site.client)
    verify_set(vault, key)
    return checks, size


def restore(site, retired, vault, key, passphrase, gen, size):
    verify_set(vault, key)
    stage = site.home / "stage"
    offline_bundle.restore(vault / "database-posix.bundle", stage)
    require((site.data / "direct-client").stat().st_size == size, "POSIX writer marker missing")
    path = site.home / "recovered.json"
    private_path = site.home / "secrets.json"
    offline_bundle.stage_configuration(stage, path)
    offline_bundle.decrypt_staged_secrets(stage, passphrase, private_path)
    require(private_path.stat().st_mode & 0o077 == 0, "Unsafe key permissions")
    protected = json.loads(private_path.read_text())
    require(
        protected["generation"] == str(gen) and protected["jwt_secret"] == retired.jwt,
        "Wrong snapshot generation or secret",
    )
    require(site.jwt != protected["jwt_secret"], "Old signing key reused")
    private_path.unlink()
    site.start()
    require(site.system_id != retired.system_id and site.node != retired.node, "Reused a source service")
    site.setup_bucket(json.loads(protected["garage"]))
    with closing(site.s3(retired.access, retired.secret)) as old:
        reject_put(old)
    require(
        postgres_online_backup.restore(stage / "database.dump", target_database_url=site.url)["complete"],
        "PostgreSQL restore failed",
    )
    require(site.pg.scalar("SELECT max(gen) FROM direct_generation") == gen, "Database generation lost")
    require(not site.pg.scalar("SELECT count(*) FROM pg_roles WHERE rolname='external_writer'"), "Old login restored")
    export = vault / "s3-objects"
    s3_recovery.restore_s3(site.client, BUCKET, export)
    require(s3_recovery.verify_target_s3(site.client, BUCKET, export, strict=True)["complete"], "S3 mismatch")
    return json.loads(path.read_text())


def drill(work):
    vault = work / "vault"
    vault.mkdir()
    witness = private(work / "generation", "0")
    key = private(work / "control-key", secrets.token_hex(32))
    passphrase = private(work / "passphrase", secrets.token_urlsafe(36))
    wrong = private(work / "unrelated", secrets.token_hex(32))
    ports = reserve_ports(9)
    sites = [Site(work / name, ports[n : n + 3]) for n, name in zip((0, 3, 6), ("origin", "alternate", "rebuilt"))]
    admin = "Aa1!" + secrets.token_urlsafe(26)
    config = {"public_url": "https://packsphere.invalid", "max_upload_mib": 17}
    samples = []
    events = []
    try:
        first = sites[0]
        first.start()
        first.setup_bucket(dict(bucket=BUCKET, max_objects=64, website=False, permissions="RW"))
        session, _ = configure(first, admin, config, samples)
        for gen, (source, dst) in enumerate(zip(sites, sites[1:]), 1):
            backup = vault / str(gen)
            start = time.monotonic()
            checks, size = capture(source, backup, witness, gen, config, key, passphrase)
            try:
                verify_set(backup, wrong)
            except recovery_set.RecoverySetError:
                pass
            else:
                raise RuntimeError("Wrong signing key accepted")
            loss = time.monotonic()
            source.lose()
            recovered = restore(dst, source, backup, key, passphrase, gen, size)
            require(recovered == config, "Configuration drift")
            acknowledged = 2 * len(samples)
            session, restored = configure(dst, admin, recovered, samples, session)
            require(restored == acknowledged, "Lost acknowledged data")
            elapsed = time.monotonic() - loss
            events.append(
                {
                    "generation": gen,
                    "fence_checks": checks,
                    "capture_seconds": round(loss - start, 4),
                    "rto_seconds": round(elapsed, 4),
                    "acknowledged_objects": acknowledged,
                    "recovered_objects": restored,
                    "rpo_lost_writes": acknowledged - restored,
                    "new_writes_verified": 2,
                }
            )
            require(elapsed <= RTO_BUDGET, "Laboratory RTO exceeded")
    finally:
        for site in reversed(sites):
            site.stop()
    return events


def evidence(output, events):
    require(len(events) == 2, "Both recovery and reentry must complete")
    for generation, event in enumerate(events, 1):
        require(
            event["generation"] == generation
            and event["fence_checks"] > 0
            and 0 < event["rto_seconds"] <= RTO_BUDGET
            and math.isfinite(event["capture_seconds"])
            and event["capture_seconds"] > 0
            and event["acknowledged_objects"] == event["recovered_objects"] == generation * 2
            and event["rpo_lost_writes"] == 0
            and event["new_writes_verified"] == 2,
            "Incomplete recovery measurements",
        )
    run = os.environ.get("GITHUB_RUN_ID", "local")
    sha = os.environ.get("GITHUB_SHA", "")
    require(not sha or re.fullmatch(r"[a-f0-9]{40}", sha), "Invalid commit")
    require(run == "local" or run.isdecimal() and sha, "Invalid Actions provenance")
    verified = datetime.now(timezone.utc).isoformat()
    report = {
        "scope": "isolated processes on one host",
        "source_sha": sha,
        "run_id": run,
        "completed": verified,
        "path": ["origin", "alternate", "rebuilt"],
        "events": events,
        "rto_budget_seconds": RTO_BUDGET,
        "rpo_budget_lost_writes": 0,
        "write_mode": "quiesced",
        "bucket_profile": "Garage native",
        "checks": list(CHECKS),
    }
    output.mkdir(mode=0o700)
    path = output / "site-recovery.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    row = {
        "passed": True,
        "run_id": run,
        "verifier": "PackSphere isolated DR lab",
        "verified_at": verified,
        "report_file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    manifest = {"source_sha": sha, "disaster_recovery": dict.fromkeys(report["checks"], row)}
    result = evaluate(manifest, report_dir=output, require_reports=True)
    require(result["domains"]["disaster_recovery"]["ready"] and not result["ready"], "Evidence mismatch")
    (output / "dr-evidence.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(os.geteuid() != 0, "Run unprivileged")
    os.umask(0o077)
    for k in list(os.environ):
        if k.startswith(("PG", "PACKSPHERE_", "GARAGE_", "AWS_")):
            del os.environ[k]
    os.environ.update(
        AWS_EC2_METADATA_DISABLED="true",
        NO_PROXY="127.0.0.1,localhost",
        no_proxy="127.0.0.1,localhost",
        PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE=secrets.token_hex(12),
    )
    with tempfile.TemporaryDirectory(prefix="ps-site-") as path:
        events = drill(Path(path))
    evidence(args.output, events)


if __name__ == "__main__":
    main()
