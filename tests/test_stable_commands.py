"""Check public command parsing and one-shot worker behavior without external services."""

from contextlib import nullcontext
import importlib
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import json
import pytest
import packsphere
from packsphere import queue_worker as q
from packsphere.config import Settings
from ephemeral_credentials import TEST_JWT_SECRET, TEST_PASSWORD

COMMANDS = sorted(
    p.stem for p in Path(packsphere.__file__).parent.glob("*.py") if p.stem != "cli" and "\ndef main(" in p.read_text()
)


@pytest.mark.parametrize("command", COMMANDS)
def test_command_usage(monkeypatch, capsys, command):
    module = importlib.import_module("packsphere." + command)
    monkeypatch.setattr(sys, "argv", [command, "--help"])
    with pytest.raises(SystemExit) as result:
        module.main()
    assert result.value.code == 0 and "--help" in capsys.readouterr().out


def test_server_command(monkeypatch):
    from packsphere import cli

    run = Mock()
    monkeypatch.setattr(cli, "create_app", lambda: "app")
    monkeypatch.setattr(cli.uvicorn, "run", run)
    monkeypatch.setenv("PACKSPHERE_PORT", "1234")
    monkeypatch.delenv("PACKSPHERE_HOST", raising=False)
    cli.main()
    run.assert_called_once_with("app", host="127.0.0.1", port=1234)


@pytest.fixture
def offline(tmp_path, monkeypatch):
    monkeypatch.setenv("PACKSPHERE_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("PACKSPHERE_STORAGE_ROOT", str(tmp_path / "data"))
    monkeypatch.setenv("PACKSPHERE_JWT_SECRET", TEST_JWT_SECRET)
    monkeypatch.setenv("PACKSPHERE_BOOTSTRAP_PASSWORD", TEST_PASSWORD)
    monkeypatch.delenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", raising=False)
    return Settings()


@pytest.mark.parametrize(
    "kind,mode,ok",
    [
        ("backup", "manual", True),
        ("mirror", "manual", True),
        ("mirror", "removed", False),
        ("oci_replica", "manual", True),
        ("oci_replica", "scheduled", True),
        ("oci_replica", "unsigned", False),
        ("invalid", "manual", False),
        ("mirror", "lost", False),
        ("oci_replica", "lost", False),
        ("mirror", "broken", False),
    ],
)
def test_queue_commit(offline, monkeypatch, kind, mode, ok):
    payload = dict(name="pkg", scheduled=mode in ("scheduled", "unsigned"))
    digest = "a" * 64 if mode == "scheduled" else None
    if digest:
        payload["definition_sha256"] = digest
    job = SimpleNamespace(kind=kind, id=123, payload=json.dumps(payload), lease_token="lease")
    complete = Mock(return_value=ok)
    guard = Mock(return_value=True)
    backup = Mock()
    reports = Mock()

    def mirror(entry, root, **kw):
        kw["progress"](dict(files=1))
        if kw["pre_publish"]():
            with kw["publication_barrier"]():
                pass
        return dict(files=1, bytes=100)

    def replicate(root, name, **kw):
        kw["report"](dict(files=1))
        kw["publication_guard"]()
        return dict(bytes_downloaded=100)

    replica = Mock(side_effect=replicate)
    for name, value in dict(
        install_shutdown_handlers=Mock(),
        claim=Mock(return_value=job),
        run_queued_backup=backup,
        load_config=lambda _: dict(mirrors=[] if mode == "removed" else [dict(name="pkg")]),
        complete_and_report=complete,
        lease_publication_guard=guard,
        write_report=reports,
        run_mirror=mirror,
        replicate=replica,
        distributed_mirror_lock=lambda *a: nullcontext(lambda: None),
        mirror_publication_barrier=lambda *a: nullcontext(),
        enqueue_due=Mock(),
        prune_reports=Mock(),
    ).items():
        monkeypatch.setattr(q, name, value)
    if mode in ("lost", "broken"):

        class Heartbeat:
            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                with monkeypatch.context() as m:
                    m.setattr(q.threading.Event, "wait", lambda *a: False)
                    self.target()

            def join(self, *a, **kw):
                pass

            def is_alive(self):
                return False

        monkeypatch.setattr(q.threading, "Thread", Heartbeat)
        monkeypatch.setattr(q, "renew", Mock(return_value=False, side_effect=OSError if mode == "broken" else None))
    monkeypatch.setattr(sys, "argv", ["queue", "--once"])
    q.main()
    complete.assert_called_once()
    assert complete.call_args.kwargs["success"] is ok
    assert complete.call_args.kwargs["heartbeat_lost"] == (mode in ("lost", "broken"))
    if kind == "backup":
        backup.assert_called_once()
    if kind == "oci_replica" and ok:
        assert replica.call_args.kwargs["expected_definition_digest"] == digest
    if mode == "unsigned":
        replica.assert_not_called()
    if kind in ("mirror", "oci_replica") and ok:
        guard.assert_called_once()
        assert reports.call_args.args[2]["event"] == "transfer_finished_pending_commit"


@pytest.mark.parametrize(
    "command,args",
    [
        ("reservation_worker", "--once --dry-run"),
        ("audit_worker", "--once"),
        ("oci_maintenance", "--once --staging --dry-run --max-reclaim-mib 2"),
        ("publication_journal", "--oci --apply-verified"),
        ("oci_metering_reconcile", "--apply"),
        ("publication_journal", "--dry-run"),
        ("publication_journal", ""),
        ("artifact_reconcile", "--no-hash"),
        ("worker", "--once"),
        ("storage_metering_worker", "--once"),
        ("publication_recovery_worker", "--once --dry-run"),
    ],
)
def test_idle_worker(command, args, offline):
    from packsphere.db import Base, make_engine

    engine = make_engine(offline)
    Base.metadata.create_all(engine)
    Path(offline.storage_root).mkdir(exist_ok=True)
    engine.dispose()
    assert importlib.import_module("packsphere." + command).main(args.split()) in (None, 0)


@pytest.mark.parametrize(
    "command,flag",
    [
        (c, flag)
        for c, flags in {
            "oci_maintenance": "interval-hours age-hours limit tenant-id max-reclaim-mib repository",
            "reservation_worker": "limit tenant-id interval-hours",
            "audit_worker": "interval-hours",
            "worker": "limit interval",
        }.items()
        for flag in flags.split()
    ],
)
def test_worker_limits(command, flag):
    with pytest.raises(SystemExit) as result:
        importlib.import_module("packsphere." + command).main(["--" + flag, "BAD" if flag == "repository" else "0"])
    assert result.value.code == 2


def test_local_backups(offline, monkeypatch, tmp_path, capsys):
    from packsphere import backup_worker, backup_restore

    monkeypatch.setenv("PACKSPHERE_BACKUP_ENABLED", "true")
    monkeypatch.setenv("PACKSPHERE_BACKUP_PATH", str(tmp_path / "backup"))
    assert backup_worker.main(["--once"]) in (0, None)
    for args in ([], ["--restore-to", str(tmp_path / "restored")]):
        monkeypatch.setattr(sys, "argv", ["backup", "1", *args])
        backup_restore.main()
        assert json.loads(capsys.readouterr().out)
    assert (tmp_path / "restored").exists()
    monkeypatch.setattr(sys, "argv", ["backup", "2"])
    with pytest.raises(ValueError, match="not found"):
        backup_restore.main()
    monkeypatch.setenv("PACKSPHERE_BACKUP_ENABLED", "false")
    assert backup_worker.main(["--once"]) == 0


@pytest.mark.parametrize("command", ["backup_worker", "audit_worker", "queue_worker"])
def test_fenced_workers_require_postgres(offline, monkeypatch, command):
    monkeypatch.setenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", "test")
    monkeypatch.setenv("PACKSPHERE_BACKUP_ENABLED", "true")
    monkeypatch.setattr(sys, "argv", [command, "--once"])
    monkeypatch.setattr(q, "install_shutdown_handlers", Mock())
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        importlib.import_module("packsphere." + command).main()


def test_sftp_listener(offline, monkeypatch, tmp_path):
    from unittest.mock import MagicMock
    from packsphere import sftp_gateway as gw

    key = tmp_path / "key"
    monkeypatch.setattr(sys, "argv", ["sftp", "--host-key", str(key)])
    with pytest.raises(SystemExit):
        gw.main()
    key.touch(mode=0o600)
    monkeypatch.setattr(gw.ssh.PKey, "from_path", Mock(return_value="key"))
    listener = MagicMock()
    server = Mock()
    monkeypatch.setattr(gw.socket, "create_server", listener)
    monkeypatch.setattr(gw, "serve", server)
    gw.main()
    listener.assert_called_once_with(("127.0.0.1", 2222))
    assert server.call_args.args[1] == "key"


def test_admin_audit_evidence(offline, tmp_path, capsys):
    from packsphere import audit_evidence as ae, audit, audit_cli
    from packsphere.db import Base, make_engine, session_factory
    import secrets

    key = secrets.token_bytes(32)
    private = tmp_path / "key"
    private.write_bytes(key)
    private.chmod(0o600)
    engine = make_engine(offline)
    Base.metadata.create_all(engine)
    with session_factory(engine)() as db:
        for i in range(3):
            audit.event(
                db, actor_id=None, tenant_id=1, action="test", resource="/resource", method="POST", status_code=200
            )
        for func in [ae.snapshot, ae.snapshot_page]:
            for args in [dict(limit=0), dict(tenant_id=0), dict(key=b"short")]:
                with pytest.raises(ValueError):
                    func(db, **args)
        for args in [dict(after_id=-1), dict(through_id=-1), dict(through_id=1, after_id=2)]:
            with pytest.raises(ValueError):
                ae.snapshot_page(db, **args)
        signed = ae.snapshot(db, tenant_id=1, key=key)
        page = ae.snapshot_page(db, tenant_id=1, key=key, limit=1)
    engine.dispose()
    for doc, verify in [(signed, ae.verify), (page, ae.verify_page)]:
        assert verify(doc, key=key)["authenticated"]
        with pytest.raises(ValueError):
            verify(doc)
        row = doc["records"][0]
        bad = [
            None,
            {},
            dict(schema="bad"),
            dict(tenant_id=0),
            dict(count=-1),
            dict(hmac_sha256=1),
            *[
                dict(records=[changed, *doc["records"][1:]])
                for changed in [{}, dict(row, request_id=1), dict(row, id=0), dict(row, tenant_id=2)]
            ],
        ]
        bad.extend([dict(after_id=-1), dict(next_cursor=0), dict(has_more=1)] if doc is page else [dict(watermark=-1)])
        for change in bad:
            invalid = {**doc, **change} if change else change
            with pytest.raises(ValueError):
                verify(invalid, key=key)
    for operation, verify in [
        ("evidence", "verify-evidence"),
        ("archive-evidence", "verify-archive"),
        ("export-bundle", "verify-bundle"),
    ]:
        file = str(tmp_path / operation)
        opts = ["--hmac-key-file", str(private)]
        audit_cli.main([operation, file, *opts, *(["--page-size", "1"] if operation != "evidence" else [])])
        assert json.loads(capsys.readouterr().out)
        audit_cli.main([verify, file, *opts, "--require-authentication"])
        assert json.loads(capsys.readouterr().out)
    for command in [["stats"], ["list"], ["export", str(tmp_path / "csv")], ["reconcile-intents"], ["prune"]]:
        audit_cli.main(command)
        assert json.loads(capsys.readouterr().out)
    with pytest.raises(SystemExit):
        audit_cli.main(["list", "--tenant", "0"])


def test_portfolio_contract(offline, tmp_path, monkeypatch):
    from packsphere import billing_portfolio as bp, billing_portfolio_cli as cli, billing_closeout_cli as close
    from test_billing_portfolio_auth_r214 import evidence
    from test_billing_closeout_cli_r163 import payload
    from unittest.mock import MagicMock
    import secrets

    key = tmp_path / "key"
    key.write_bytes(secrets.token_bytes(48))
    key.chmod(0o600)
    for module, path in [(cli, tmp_path / "portfolio"), (close, tmp_path / "close")]:
        with pytest.raises(ValueError, match="PostgreSQL"):
            module.main(["export", "7", str(path)])
    monkeypatch.setattr(cli, "portfolio_snapshot", Mock(return_value=evidence()))
    path = tmp_path / "portfolio"
    cli.export_file(MagicMock(), 7, path, hmac_key=key.read_bytes())
    assert cli.main(["verify", str(path), "--require-authentication", "--hmac-key-file", str(key)]) == 0
    with pytest.raises(ValueError):
        cli.export_file(MagicMock(), 7, path)
    (tmp_path / "close").write_text(json.dumps(payload()))
    assert close.main(["verify", str(tmp_path / "close")]) == 0
    doc = evidence()
    for change in [
        dict(tenant_id=0),
        dict(through_id=-1),
        dict(count=-1),
        dict(verified_payment=True),
        dict(notice="fake"),
        dict(pages=None),
        dict(pages=[]),
        dict(summary={}),
        dict(pages=[{}]),
        dict(evidence_pages=[{}]),
        dict(pages=[dict(doc["pages"][0], count=1)]),
    ]:
        with pytest.raises(ValueError):
            bp.verify_portfolio_evidence({**doc, **change})
    for change in [dict(tenant_id=1), dict(count=1), dict(notice="bad"), dict(items=None), dict(summary={})]:
        page = {**doc["evidence_pages"][0], **change}
        with pytest.raises(ValueError):
            bp.verify_portfolio_evidence(dict(doc, evidence_pages=[page]))


def test_read_write_barrier(monkeypatch):
    from packsphere import http_fencing as guard
    from fastapi.testclient import TestClient
    from starlette.responses import Response
    from contextlib import contextmanager

    assert not guard.needs_barrier({"type": "websocket"})
    verify = Mock()
    lock = Mock(return_value=nullcontext(verify))
    monkeypatch.setattr(guard, "coordinated_writer_lock", lock)
    client = TestClient(guard.CaptureBarrier(Response(b"content"), object(), "test"))
    assert client.get("/healthz").status_code == 200
    assert client.head("/api/data").status_code == 200
    lock.assert_not_called()
    assert client.get("/api/data").content == b"content"
    assert client.post("/data").status_code == 200
    assert verify.call_count == 2

    @contextmanager
    def busy():
        raise guard.WriterFenceBusy
        yield

    lock.return_value = busy()
    assert client.put("/data").status_code == 503


@pytest.mark.parametrize(
    "command",
    [name for name in COMMANDS if "__main__" in (Path(packsphere.__file__).parent / (name + ".py")).read_text()],
)
def test_module_entry_point(command, monkeypatch, capsys):
    """The python -m form must route help to the parser without starting a service."""
    import runpy

    module = "packsphere." + command
    monkeypatch.setattr(sys, "argv", [module, "--help"])
    monkeypatch.delitem(sys.modules, module, raising=False)
    with pytest.raises(SystemExit) as result:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    assert result.value.code == 0 and "--help" in capsys.readouterr().out
