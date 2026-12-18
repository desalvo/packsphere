import hashlib
import json
import os
from pathlib import Path
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from packsphere.mirror import MirrorError, load_config, run_mirror, safe_path, main


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = b"PackSphere mirror test\n"
        if self.path == "/mirror-index.json":
            data = json.dumps(
                {"files": [{"path": "packages/test.deb", "sha256": hashlib.sha256(data).hexdigest()}]}
            ).encode()
        elif self.path != "/packages/test.deb":
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=srv.serve_forever, daemon=True)
    worker.start()
    try:
        yield "http://127.0.0.1:%d/" % srv.server_port
    finally:
        srv.shutdown()
        srv.server_close()


def test_http_snapshot_publish_and_dry_run(tmp_path, server):
    entry = {"name": "apt-upstream", "protocol": "http", "url": server, "max_bytes": 4096}
    dry = run_mirror(entry, tmp_path, dry_run=True)
    assert dry["files"] == 1
    assert not (tmp_path / "apt-upstream" / "CURRENT").exists()
    report = run_mirror(entry, tmp_path)
    assert report["status"] == "ok"
    current = (tmp_path / "apt-upstream" / "CURRENT").read_text().strip()
    assert (tmp_path / "apt-upstream" / current / "packages" / "test.deb").read_bytes() == b"PackSphere mirror test\n"
    second = run_mirror(entry, tmp_path)
    assert second["files"] == 1
    assert (tmp_path / "apt-upstream" / current / "packages" / "test.deb").exists()


def test_byte_limit_does_not_replace_current(tmp_path, server):
    entry = {"name": "test", "protocol": "http", "url": server, "max_bytes": 4096}
    run_mirror(entry, tmp_path)
    before = (tmp_path / "test" / "CURRENT").read_text()
    entry["max_bytes"] = 1
    with pytest.raises(MirrorError):
        run_mirror(entry, tmp_path)
    assert (tmp_path / "test" / "CURRENT").read_text() == before


@pytest.mark.parametrize("path", ["../evil", "/absolute", "one/../two", "a//b", "a/./b", ""])
def test_traversal_rejected(path):
    with pytest.raises(MirrorError):
        safe_path(path)


def test_config_validation(tmp_path):
    f = tmp_path / "mirrors.json"
    f.write_text(
        json.dumps(
            {"mirrors": [{"name": "source", "protocol": "https", "url": "https://example.com", "interval_seconds": 60}]}
        )
    )
    assert load_config(f)["mirrors"][0]["name"] == "source"
    f.write_text(
        json.dumps({"mirrors": [{"name": "source", "protocol": "https"}, {"name": "source", "protocol": "s3"}]})
    )
    with pytest.raises(MirrorError):
        load_config(f)


def test_once_cli(tmp_path, server):
    config = tmp_path / "mirror.json"
    config.write_text(json.dumps({"mirrors": [{"name": "demo", "protocol": "http", "url": server}]}))
    assert main(["--config", str(config), "--root", str(tmp_path / "out"), "--once"]) == 0


def test_persisted_success_and_status(tmp_path, server, capsys):
    entry = {"name": "persisted", "protocol": "http", "url": server, "retain_snapshots": 2}
    root = tmp_path / "root"
    report = run_mirror(entry, root)
    from packsphere.mirror import mirror_status

    state = mirror_status(root, "persisted")
    assert state["last_success"] == report["last_success"]
    assert state["files"] == 1
    config = tmp_path / "cfg.json"
    config.write_text(json.dumps({"mirrors": [entry]}))
    assert main(["--config", str(config), "--root", str(root), "--status"]) == 0
    assert "persisted" in capsys.readouterr().out


def test_retention_preserves_current_and_previous(tmp_path, server):
    root = tmp_path / "root"
    entry = {"name": "retained", "protocol": "http", "url": server, "retain_snapshots": 2}
    for _ in range(4):
        run_mirror(entry, root)
    directory = root / "retained"
    snapshots = list(directory.glob("snapshot-*"))
    assert len(snapshots) == 2
    assert (directory / (directory / "CURRENT").read_text().strip()).is_dir()


def test_invalid_retention_rejected(tmp_path):
    config = tmp_path / "config.json"
    for invalid in [0, -1, True, "3", 1001]:
        config.write_text(
            json.dumps(
                {
                    "mirrors": [
                        {"name": "x", "protocol": "https", "url": "https://example.org/", "retain_snapshots": invalid}
                    ]
                }
            )
        )
        with pytest.raises(MirrorError):
            load_config(config)


def test_corrupt_state_not_silently_ignored(tmp_path):
    from packsphere.mirror import mirror_status

    directory = tmp_path / "demo"
    directory.mkdir()
    (directory / "state.json").write_text("{bad-json")
    with pytest.raises(MirrorError):
        mirror_status(tmp_path, "demo")
