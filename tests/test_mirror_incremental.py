import hashlib
import json
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from threading import Thread
import pytest
from packsphere.mirror import run_mirror, MirrorError

PAYLOAD = b"unchanged verified artifact"


class Remote(BaseHTTPRequestHandler):
    requests = 0

    def do_GET(self):
        if self.path == "/mirror-index.json":
            data = json.dumps({"files": [{"path": "a.pkg", "sha256": hashlib.sha256(PAYLOAD).hexdigest()}]}).encode()
        elif self.path == "/a.pkg":
            type(self).requests += 1
            data = PAYLOAD
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def remote():
    Remote.requests = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), Remote)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield "http://127.0.0.1:%d/" % server.server_port
    server.shutdown()
    server.server_close()


def test_verified_reuse_does_not_download_unchanged_file(tmp_path, remote):
    e = {"name": "inc", "protocol": "http", "url": remote}
    run_mirror(e, tmp_path)
    seen = []
    run_mirror(e, tmp_path, progress=seen.append)
    assert Remote.requests == 1
    assert any(x["event"] == "reused" for x in seen)


def test_corrupt_prior_snapshot_is_not_reused(tmp_path, remote):
    e = {"name": "inc", "protocol": "http", "url": remote}
    run_mirror(e, tmp_path)
    p = tmp_path / "inc"
    snapshot = (p / "CURRENT").read_text().strip()
    (p / snapshot / "a.pkg").write_bytes(b"corrupt")
    # r106: a tampered published snapshot is no longer silently replaced.
    # The operator must quarantine/recover the damaged publication offline.
    with pytest.raises(MirrorError, match="reconciliation"):
        run_mirror(e, tmp_path)
    assert Remote.requests == 1


def test_dry_run_always_downloads(tmp_path, remote):
    e = {"name": "inc", "protocol": "http", "url": remote}
    run_mirror(e, tmp_path)
    old = (tmp_path / "inc" / "CURRENT").read_text()
    run_mirror(e, tmp_path, dry_run=True)
    assert Remote.requests == 2
    assert (tmp_path / "inc" / "CURRENT").read_text() == old


def test_second_lease_barrier_blocks_publishing(tmp_path, remote):
    e = {"name": "inc", "protocol": "http", "url": remote}
    run_mirror(e, tmp_path)
    old = (tmp_path / "inc" / "CURRENT").read_text()
    attempts = []

    def lease():
        attempts.append(1)
        return len(attempts) == 1

    with pytest.raises(MirrorError, match="lease expired"):
        run_mirror(e, tmp_path, pre_publish=lease)
    assert len(attempts) == 2
    assert (tmp_path / "inc" / "CURRENT").read_text() == old


def test_budget_still_bounds_logical_snapshot(tmp_path, remote):
    e = {"name": "inc", "protocol": "http", "url": remote, "max_bytes": 1000}
    run_mirror(e, tmp_path)
    e["max_bytes"] = 1
    with pytest.raises(MirrorError, match="byte limit"):
        run_mirror(e, tmp_path)
