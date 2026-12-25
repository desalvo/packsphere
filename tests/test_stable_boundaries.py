"""Cross-check command boundaries and fail-closed administrative responses."""

import io
import json
import sys
import tarfile
from unittest.mock import Mock
import pytest
from packsphere import (
    recovery_set,
    recovery_readiness,
    postgres_online_backup as pg,
    artifact_snapshot as snapshots,
    audit_bundle as audit,
)
from test_recovery_set_r95 import setup as inputs
from test_s3_recovery_r91 import RestoreClient
from test_core import auth


def test_set_commands(tmp_path, monkeypatch):
    bundle, storage, _ = inputs(tmp_path)
    attestation = str(tmp_path / "proof")
    args = [str(bundle), str(storage)]
    with pytest.raises(SystemExit):
        recovery_set.main(["create", *args, attestation])
    assert recovery_set.main(["create", *args, attestation, "--writers-stopped"]) == 0
    assert recovery_set.main(["verify", attestation, *args]) == 0
    monkeypatch.setitem(sys.modules, "boto3", Mock(client=Mock(return_value=RestoreClient({}))))
    assert recovery_set.main(["preflight", attestation, *args, "bucket"]) == 0
    op = Mock(return_value={"ready_for_manual_activation": False})
    monkeypatch.setattr(recovery_readiness, "assess", op)
    assert recovery_readiness.main([attestation, *args, str(tmp_path / "target"), "--s3-bucket", "bucket"]) == 3
    op.side_effect = ValueError
    with pytest.raises(SystemExit):
        recovery_readiness.main([attestation, *args, str(tmp_path / "target")])


def test_postgres_options(tmp_path):
    target = tmp_path / "backup"
    url = "postgresql://localhost/lab"
    for kwargs in [dict(timeout=0), dict(pg_restore="/outside")]:
        with pytest.raises(ValueError):
            pg.restore(target, target_database_url=url, **kwargs)
        with pytest.raises(ValueError):
            pg.inspect(target, **kwargs)
    with pytest.raises(ValueError):
        pg.restore(target, target_database_url=url, psql="/outside")
    with pytest.raises(ValueError):
        pg.create(target, pg_dump="/outside")
    with pytest.raises(SystemExit):
        pg.main([])

    def dump(argv, **kw):
        assert url in argv
        kw["stdout"].write(b"PGDMPdata")
        return Mock(returncode=0)

    pg.create(target, database_url=url, runner=dump)
    assert target.read_bytes() == b"PGDMPdata"


def test_snapshot_boundaries(tmp_path):
    src = tmp_path / "src"
    dst = tmp_path / "out"
    with pytest.raises(ValueError):
        snapshots.create_snapshot(src, dst)
    src.mkdir()
    with pytest.raises(ValueError):
        snapshots.create_snapshot(src, src / "unsafe")
    with pytest.raises(ValueError):
        snapshots.create_snapshot(src, tmp_path / "missing/out")
    (src / "link").symlink_to(tmp_path)
    with pytest.raises(ValueError):
        snapshots.create_snapshot(src, dst)
    (src / "link").unlink()
    row = dict(path="pkg", size=1, sha256="a" * 64)
    for name, obj in [
        ("wrong", {}),
        ("MANIFEST.json", {}),
        *[
            ("MANIFEST.json", dict(format="packsphere-posix-artifacts-v1", entries=entries))
            for entries in [[{}], [row, row], [row]]
        ],
    ]:
        with tarfile.open(dst, "w") as archive:
            data = json.dumps(obj).encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
            archive.addfile(tarfile.TarInfo("bad"))
        with pytest.raises(ValueError):
            snapshots.verify_snapshot(dst)
    with pytest.raises(FileExistsError):
        snapshots.create_snapshot(src, dst)
    with pytest.raises(ValueError):
        snapshots.restore_snapshot(dst, tmp_path / "absent/target")


def test_audit_bundle_failures(tmp_path, monkeypatch):
    directory = tmp_path / "audit"
    with pytest.raises(ValueError):
        audit.export(None, directory, page_size=0)
    monkeypatch.setattr(audit.audit_evidence, "snapshot_page", Mock(side_effect=ValueError))
    with pytest.raises(ValueError):
        audit.export(None, directory)
    assert not directory.exists()
    directory.mkdir()
    base = dict(schema="packsphere.audit.bundle.v1", pages=[], tenant_id=None, through_id=0, count=0)
    for doc in [[], {}, base, dict(base, pages=[{}]), dict(base, count=-1, pages=[{}])]:
        (directory / "manifest.json").write_text(json.dumps(doc))
        with pytest.raises(ValueError):
            audit.verify(directory)
    with pytest.raises(ValueError):
        audit.verify(directory, require_authentication=True)
    with pytest.raises(ValueError):
        audit._read(None, "outside", 1)


def test_read_only_documents_and_repository_routes(client, monkeypatch):
    from packsphere import billing_document as bd

    h = auth(client)
    root = "/api/tenants/default/"
    doc = root + "billing/drafts/1/document.json"
    assert client.get(doc, headers=h).status_code == 404
    monkeypatch.setattr(bd, "build_document", Mock(side_effect=[ValueError("bad"), {"sha256": "a" * 64}]))
    monkeypatch.setattr(bd, "export_json", Mock(return_value=b"{}"))
    assert client.get(doc, headers=h).status_code == 409
    assert client.get(doc, headers=h).headers["X-Document-SHA256"] == "a" * 64
    for slug in ("default", "unknown"):
        for prefix, suffix in [("repositories", "pkg"), ("snapshots", "a" * 32 + "/pkg")]:
            assert client.get(f"/{prefix}/{slug}/demo/apt/stable/lab/{suffix}").status_code == 404
    assert client.post(root + "repositories/demo/apt/stable/lab/rollback/bad", headers=h).status_code == 422
    assert (
        client.post(root + "ledger", headers=h, json=dict(event_key="test", kind="bad", quantity=1)).status_code == 422
    )
    assert client.post("/api/ci/default/github-oidc/exchange", json=dict(id_token="unused")).status_code == 403


def test_gate_recomputes_counts():
    from scripts.stable_checks import coverage

    totals = dict(num_statements=80, covered_lines=75, num_branches=20, covered_branches=15)
    assert coverage(totals)["percent"] == 90
    for changes in (
        dict(covered_branches=14, percent=100),
        dict(covered_lines=81),
        dict(covered_lines=True),
        dict(num_branches=0),
    ):
        with pytest.raises(ValueError):
            coverage({**totals, **changes})
