"""Outbound requests must protect credentials before connecting or following redirects."""

from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import ssl
import threading
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from packsphere import backups, mirror, repositories
from packsphere.http_request import NoRedirect, http_request


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/hosts",
        "ftp://example.test/",
        "http://example.test/",
        "https://user:pass@example.test/",
        "https://@example.test/",
        "https:///missing-host",
        "https://example.test/path#fragment",
        "https://example.test/a\nb",
        "https://example.test/path\\name",
    ],
)
def test_invalid_url_rejected_before_credentials_attached(url):
    with pytest.raises(ValueError):
        http_request(url, headers={"Authorization": "Bearer example"})


def test_mirror_credentials_refused_before_reading_secret(tmp_path):
    entry = {"url": "http://example.test/", "protocol": "http", "token_file": str(tmp_path / "missing")}
    with pytest.raises(mirror.MirrorError, match="requires HTTPS"):
        mirror._download_http(entry, tmp_path, 100)


@pytest.mark.parametrize("target", ["https://other.example/repo/", "https://example.test/repo/%2e%2e/private"])
def test_mirror_rejects_redirect_outside_repository(target):
    url = "https://example.test/repo/"
    handler = mirror._MirrorRedirect(url)
    with pytest.raises(mirror.MirrorError):
        handler.redirect_request(http_request(url), None, 302, "Found", {}, target)


def test_redirect_policy_applies_before_follow_up_network_request():
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(302 if self.path == "/repo/start" else 200)
            self.send_header("Location", "/repo/finish")
            self.end_headers()

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f"http://127.0.0.1:{server.server_port}/repo/"
        try:
            request = http_request(base + "start", allow_http=True, headers={"Authorization": "Bearer synthetic"})
            with pytest.raises(mirror.MirrorError, match="Authenticated mirror"):
                mirror._open_http(base, request, timeout=5)
            assert seen == ["/repo/start"]
            with mirror._open_http(base, http_request(base + "start", allow_http=True), timeout=5) as response:
                assert response.status == 200
            assert seen == ["/repo/start", "/repo/start", "/repo/finish"]
        finally:
            server.shutdown()
            worker.join(timeout=5)


@pytest.mark.parametrize("options", [{"username": "admin"}, {"password_file": "missing"}])
def test_plain_ftp_does_not_send_credentials(tmp_path, monkeypatch, options):
    connect = Mock()
    monkeypatch.setattr(mirror.ftplib, "FTP", connect)
    entry = {"url": "ftp://repo.test/", "protocol": "ftp", **options}
    with pytest.raises(mirror.MirrorError, match="FTPS"):
        mirror._ftp_files(entry, tmp_path, 100)
    connect.assert_not_called()


def test_ftps_verifies_certificate_and_protects_data_before_listing(tmp_path, monkeypatch):
    factory = Mock()
    monkeypatch.setattr(mirror.ftplib, "FTP_TLS", factory)
    factory.return_value.mlsd.return_value = []
    assert mirror._ftp_files({"url": "ftps://repo.test/", "protocol": "ftps"}, tmp_path, 100) == 0
    context = factory.call_args.kwargs["context"]
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert factory.return_value.method_calls == [
        call.connect("repo.test", 21, timeout=30),
        call.login("anonymous", "anonymous@"),
        call.prot_p(),
        call.mlsd("/"),
        call.quit(),
    ]


def test_backup_peer_requires_https_origin_and_blocks_redirects(tmp_path, monkeypatch):
    content = tmp_path / "database.dump"
    content.write_bytes(b"backup")
    monkeypatch.setattr(backups, "read_file", lambda *_: nullcontext(content))
    opener = Mock()
    def receive(request, *, timeout):
        assert request.data.read() == b"backup"
        assert request.get_header("Content-length") == "6"
        return nullcontext(SimpleNamespace(status=201))

    opener.return_value.open.side_effect = receive
    monkeypatch.setattr("urllib.request.build_opener", opener)
    config = SimpleNamespace(backup_peer_urls=json.dumps(["https://example.test/subdir"]), backup_peer_token="x" * 48)
    with pytest.raises(ValueError, match="bare HTTPS"):
        backups.replicate_backup(config, content.name)
    opener.return_value.open.assert_not_called()
    config.backup_peer_urls = json.dumps(["https://example.test"])
    assert backups.replicate_backup(config, content.name) == ["https://example.test"]
    assert opener.call_args.args == (NoRedirect,)
    request = opener.return_value.open.call_args.args[0]
    assert request.get_method() == "PUT" and request.data.closed
    assert NoRedirect().redirect_request(request, None, 307, "Redirect", {}, "https://other.test/") is None


def test_repository_commands_reject_unexpected_executables(monkeypatch):
    execute = Mock()
    monkeypatch.setattr(repositories.subprocess, "run", execute)
    with pytest.raises(repositories.PublishError, match="Unsupported"):
        repositories._run(["arbitrary-tool"])
    monkeypatch.setattr(repositories.shutil, "which", lambda _: "./gpg")
    with pytest.raises(repositories.PublishError, match="unavailable"):
        repositories._run(["gpg", "--version"])
    execute.assert_not_called()
