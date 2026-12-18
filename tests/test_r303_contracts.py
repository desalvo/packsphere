"""r303 regression: queue DDL boundaries, public OCI realm, unified POSIX usage."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, GlobalJob
from packsphere.jobqueue import enqueue
from test_core import client, auth

ROOT = Path(__file__).resolve().parents[1]


def test_queue_ddl_matches_validated_maxima(tmp_path):
    assert GlobalJob.__table__.c.kind.type.length == 80
    assert GlobalJob.__table__.c.payload.type.length == 65536
    upgrade = (ROOT / "migrations/0010_global_jobs_payload_contract.sql").read_text()
    assert "VARCHAR(80)" in upgrade and "VARCHAR(65536)" in upgrade
    engine = create_engine(f"sqlite:///{tmp_path / 'queue.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        jid = enqueue(db, "a" * 80, {"payload": "ü" * 10000})
        assert db.get(GlobalJob, jid).kind == "a" * 80
        assert len(db.get(GlobalJob, jid).payload.encode()) > 2000
        for kind, payload in [("a" * 81, {}), ("good", {"payload": "x" * 65536})]:
            try:
                enqueue(db, kind, payload)
            except ValueError:
                pass
            else:
                raise AssertionError("Oversized queue job admitted")


def test_public_url_wizard_rejects_insecure_external_host(tmp_path):
    base = dict(
        os.environ, PACKSPHERE_BOOTSTRAP_PASSWORD="secretpassword123", PACKSPHERE_PUBLIC_HOST="registry.example.org"
    )
    cmd = [
        sys.executable,
        str(ROOT / "scripts/install_packsphere.py"),
        "--mode",
        "docker",
        "--non-interactive",
        "--output-dir",
        str(tmp_path / "out"),
    ]
    ok = subprocess.run(cmd, env=base, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    env = (tmp_path / "out/.env").read_text()
    assert "PACKSPHERE_PUBLIC_BASE_URL=https://registry.example.org\n" in env
    assert "PACKSPHERE_PUBLIC_BASE_URL" in (tmp_path / "out/compose.yml").read_text()
    invalid = subprocess.run(
        cmd, env=dict(base, PACKSPHERE_PUBLIC_BASE_URL="http://registry.example.org"), capture_output=True, text=True
    )
    assert invalid.returncode != 0


def test_usage_counts_valid_oci_blobs_without_double_counting(client, tmp_path):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "stats303"}).status_code == 201
    upload = client.post(
        "/api/tenants/stats303/artifacts/sample.txt", headers=headers, files={"file": ("sample.txt", b"1234567")}
    )
    assert upload.status_code in (200, 201), upload.text
    initial = client.get("/api/tenants/stats303/usage", headers=headers).json()["storage_bytes"]
    assert initial == 7
    from sqlalchemy import select
    from packsphere.db import Tenant
    from packsphere.db import make_engine
    from packsphere.config import Settings

    engine = make_engine(Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}"))
    with Session(engine) as db:
        tenant_id = db.scalar(select(Tenant.id).where(Tenant.slug == "stats303"))
    repo = tmp_path / "storage" / "oci" / str(tenant_id) / "repo" / "blobs" / "sha256"
    repo.mkdir(parents=True)
    data = b"v" * 768
    (repo / hashlib.sha256(data).hexdigest()).write_bytes(data)
    (repo / "invalid").write_bytes(b"not accounted")
    stats = client.get("/api/tenants/stats303/usage", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["storage_bytes"] == 775
