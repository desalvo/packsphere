import json
import subprocess
import pytest
from packsphere import postgres_online_backup as mod


def run_ok(argv, **kw):
    return subprocess.CompletedProcess(argv, 0, stdout=b"; archive toc", stderr=b"")


def test_inspect_checks_real_toc(tmp_path):
    source = tmp_path / "backup.dump"
    source.write_bytes(b"PGDMPcontents")
    result = mod.inspect(source, runner=run_ok)
    assert result["valid"] and result["bytes"] == len(b"PGDMPcontents")
    assert result["database_connected"] is False


def test_inspect_refuses_symlink(tmp_path):
    real = tmp_path / "real"
    real.write_bytes(b"PGDMPcontents")
    link = tmp_path / "link"
    link.symlink_to(real)
    with pytest.raises(mod.OnlineBackupError):
        mod.inspect(link, runner=run_ok)


def test_inspect_invalid_archive(tmp_path):
    file = tmp_path / "archive"
    file.write_bytes(b"INVALID")
    with pytest.raises(mod.OnlineBackupError):
        mod.inspect(file, runner=run_ok)


def test_inspect_pg_restore_failure(tmp_path):
    file = tmp_path / "archive"
    file.write_bytes(b"PGDMPcontents")

    def fail(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, b"", b"error")

    with pytest.raises(mod.OnlineBackupError, match="inspection failed"):
        mod.inspect(file, runner=fail)


def test_cli_restore_subcommand(monkeypatch, capsys):
    captured = {}

    def fake(archive, **kwargs):
        captured.update(archive=archive, **kwargs)
        return {"complete": True}

    monkeypatch.setattr(mod, "restore", fake)
    mod.main(["restore", "test.dump", "--target-database-url", "postgresql://db/isolated"])
    assert captured["target_database_url"] == "postgresql://db/isolated"
    assert json.loads(capsys.readouterr().out)["complete"]


def test_cli_backup_legacy(monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "create", lambda archive, **kw: calls.append(archive) or {"complete": True})
    mod.main(["test.dump"])
    assert calls == ["test.dump"]


def test_cli_inspect_subcommand(monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "inspect", lambda archive, **kw: calls.append(archive) or {"valid": True})
    mod.main(["inspect", "test.dump"])
    assert calls == ["test.dump"]


def test_restore_requires_target():
    with pytest.raises(SystemExit) as exc:
        mod.main(["restore", "test.dump"])
    assert exc.value.code == 2
