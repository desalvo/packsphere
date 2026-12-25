"""Reconciliation must keep an inconsistent or inaccessible store offline."""

from datetime import datetime
import io
import secrets
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock
import pytest
from fastapi import HTTPException
from packsphere import (
    artifact_reconcile as ar,
    file_lifecycle as files,
    storage,
    publication_journal as journal,
    storage_integration as integration,
    production_gates as gates,
    mirror_job_reports as reports,
)
from packsphere.db import Base, make_engine, session_factory, Artifact
from packsphere.config import Settings


@pytest.fixture
def sql(tmp_path):
    engine = make_engine(Settings(database_url="sqlite:///" + str(tmp_path / "db"), storage_root=str(tmp_path)))
    Base.metadata.create_all(engine)
    with session_factory(engine)() as db:
        yield db
    engine.dispose()


def test_journal_discrepancies(tmp_path, sql):
    sha = "a" * 64
    for changes in (dict(tenant_id=0), dict(key=""), dict(size=-1), dict(repository="bad/")):
        options = dict(tenant_id=1, key="artifact:pkg", digest=sha, size=4)
        with pytest.raises(ValueError):
            journal.begin(sql, **{**options, **changes})
    for op in [journal.recover_verified_artifacts, journal.recover_verified_oci, journal.recovery_candidates]:
        for options in (dict(tenant_id=-1), dict(older_than_seconds=-1), dict(limit=0)):
            with pytest.raises(ValueError):
                op(sql, tmp_path, **options)
    sql.add(Artifact(tenant_id=1, name="pkg", sha256=sha, size=4))
    journal.begin(sql, 1, "artifact:pkg", sha, 4)
    journal.begin(sql, 1, "oci-lab", sha, 4, repository="lab")
    sql.commit()
    assert not ar.inspect_tenant(sql, tmp_path, 1)["healthy"]
    for op, parent in [
        (journal.recover_verified_artifacts, tmp_path / "1"),
        (journal.recover_verified_oci, tmp_path / "oci/1/lab/blobs/sha256"),
    ]:
        parent.mkdir(parents=True)
        obj = parent / sha

        def reason():
            result = op(sql, tmp_path, older_than_seconds=0, tenant_id=1)
            assert result["committed"] == 0
            return result["items"][0]["condition"]

        assert reason() == "file_missing_or_unreadable"
        obj.mkdir()
        assert reason() == "not_regular_file"
        obj.rmdir()
        obj.write_bytes(b"bad")
        assert reason() == "size_mismatch"
        journal.recovery_candidates(sql, tmp_path, older_than_seconds=0)
        obj.unlink()
        obj.symlink_to(tmp_path / "missing")
        assert "unsafe" in reason()
    folder = tmp_path / "1"
    (folder / "oci").mkdir()
    (folder / ".incoming-hello").touch()
    (folder / "b").touch()
    (folder / ("c" * 64)).symlink_to(tmp_path)
    assert ar.inspect_tenant(sql, tmp_path, 1, limit=1)["truncated"]
    assert len(ar.inspect_tenant(sql, tmp_path, 1)["issues"]) >= 2
    with pytest.raises(ValueError):
        ar.inspect_tenant(sql, tmp_path, 1, limit=0)


def test_purge_verifies_object_identity(tmp_path):
    entry = SimpleNamespace(sha256="a" * 64, size=3, tenant_id=1)
    local = storage.PosixStore(tmp_path)
    files._remove_object(local, entry)
    (tmp_path / "1").mkdir()
    (tmp_path / "1" / entry.sha256).write_bytes(b"bad")
    with pytest.raises(storage.StorageError):
        files._remove_object(local, entry)
    with pytest.raises(storage.StorageError):
        files._remove_object(None, entry)
    cloud = storage.S3Store("test", client=Mock())
    files._remove_object(cloud, entry)
    cloud.client.delete_object.assert_called_once()
    cloud.client.delete_object.side_effect = OSError
    with pytest.raises(storage.StorageError):
        files._remove_object(cloud, entry)
    entry.tenant_id = 0
    with pytest.raises(storage.StorageError):
        files._remove_object(cloud, entry)


def test_invalid_integration(tmp_path):
    db = Mock()
    for args in [(0, "invalid", 1), (1, "", 1)]:
        with pytest.raises(ValueError):
            integration.record_change(db, *args)
    db.get.return_value = SimpleNamespace(tenant_id=1, byte_count=2)
    assert not integration.record_change(db, 1, "key", 2)
    with pytest.raises(ValueError):
        integration.record_change(db, 1, "key", 3)
    for opts in [dict(limit=0), dict(max_hours=0), {}]:
        with pytest.raises(ValueError):
            integration.sample_integrated(None, tmp_path / "absent", **opts)


def test_bad_production_inputs(tmp_path):
    key = secrets.token_bytes(48)
    doc = gates.authenticate_evidence({"release": "test"}, key)
    with pytest.raises(gates.ProductionGateError):
        gates.authenticate_evidence(doc, key)
    with pytest.raises(gates.ProductionGateError):
        gates.verify_evidence_authentication(doc, b"")
    doc["authentication"]["signature"] = "short"
    with pytest.raises(gates.ProductionGateError):
        gates.verify_evidence_authentication(doc, key)
    file = tmp_path / "file"
    file.touch()
    for opts in (dict(now=datetime(2026, 1, 1)), dict(max_age_days=0), dict(report_dir=file)):
        with pytest.raises(gates.ProductionGateError):
            gates.evaluate({}, **opts)
    for value in (None, "invalid"):
        with pytest.raises(ValueError):
            gates._parse_time(value)


def test_job_history(tmp_path):
    path = reports.report_dir(tmp_path)
    (path / "other.txt").touch()
    for i in [1, 2]:
        reports.write_report(tmp_path, i, dict(status="ok"))
    assert len(reports.list_reports(tmp_path, limit=1)) == 1
    with pytest.raises(ValueError):
        reports.write_report(tmp_path, 3, dict(updated_at="x" * 20000))
    with pytest.raises(ValueError):
        reports.prune_reports(tmp_path, dry_run=1)
    with pytest.raises(SystemExit):
        reports.main(["--root", str(tmp_path), "list", "--limit", "0"])
    path.rename(path.with_suffix(".old"))
    path.symlink_to(tmp_path)
    with pytest.raises(ValueError):
        reports.report_dir(tmp_path)


def test_sftp_read_scope():
    from packsphere import sftp_gateway as gw

    allow = Mock(return_value=(["default"], []))
    session = gw.Session((allow, Mock(return_value=[]), Mock(return_value=("file", None, None, 5))), None, None)
    assert session.get_allowed_auths("user") == "password"
    assert session.check_auth_password("", "") == gw.ssh.AUTH_FAILED
    assert session.check_channel_request("session", 1) == gw.ssh.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
    with pytest.raises(ValueError):
        gw.parts("a/..")
    with pytest.raises(ValueError):
        gw.parts("a\\b")
    view = gw.Files(session)
    assert view.stat("/").filename == "/"
    session.listing.return_value = None
    assert view.stat("/default/pkg").st_size == 5
    assert view.list_folder("/default/pkg") == gw.ssh.SFTP_FAILURE
    reader = gw.Reader(MagicMock(), io.BytesIO(b"asset"), session, ["default", "pkg"], 5, 1)
    assert reader.stat().st_size == 5
    allow.return_value = ([], [])
    assert reader.read(0, 5) == gw.ssh.SFTP_PERMISSION_DENIED
    allow.side_effect = HTTPException(401)
    assert session.check_auth_password("user", "pssftp_" + secrets.token_hex()) == gw.ssh.AUTH_FAILED
