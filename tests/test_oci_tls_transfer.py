"""Verified HTTPS loopback transfer. Set PACKSPHERE_TEST_LARGE_LAYER=1 to exceed 128 MiB."""

from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import os
import ssl
import threading
from urllib.parse import parse_qs, urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import pytest

from packsphere.oci_remote_pull import pull_registry
from packsphere.oci_mirror_import import import_layout, ImportErrorOCI


def local_tls(tmp_path, monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=2))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
        .sign(key, hashes.SHA256())
    )
    private = tmp_path / "private.pem"
    private.touch(mode=0o600)
    private.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    cert = tmp_path / "cert.pem"
    cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    monkeypatch.setenv("SSL_CERT_FILE", str(cert))
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, private)
    return context


def test_https_bearer_roundtrip_and_pinned_snapshot(tmp_path, monkeypatch):
    context = local_tls(tmp_path, monkeypatch)
    blocks = 129 if os.environ.get("PACKSPHERE_TEST_LARGE_LAYER") == "1" else 2
    chunk = b"x" * 1024**2
    length = len(chunk) * blocks
    checksum = hashlib.sha256()
    for _ in range(blocks):
        checksum.update(chunk)
    digest = "sha256:" + checksum.hexdigest()
    config = b"{}"
    cfg = "sha256:" + hashlib.sha256(config).hexdigest()
    manifest = json.dumps(
        {
            "schemaVersion": 2,
            "config": {"digest": cfg, "mediaType": "application/json", "size": 2},
            "layers": [{"digest": digest, "mediaType": "application/octet-stream", "size": length}],
        }
    ).encode()
    layout = tmp_path / "layout"
    source = layout / "blobs/sha256" / digest[7:]
    received = []
    exchanges = []

    class Registry(BaseHTTPRequestHandler):
        def send_bytes(self, payload):
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            auth = self.headers.get("Authorization")
            if self.path.startswith("/token?"):
                exchanges.append((auth, parse_qs(urlsplit(self.path).query)))
                return self.send_bytes(b'{"access_token":"session"}')
            if auth != "Bearer session":
                self.send_response(401)
                self.send_header(
                    "WWW-Authenticate",
                    f'Bearer realm="{base}/token",service="registry",scope="repository:org/tools:pull"',
                )
                self.end_headers()
                return
            if self.path.endswith(digest):
                self.send_response(200)
                self.send_header("Content-Length", str(length))
                self.end_headers()
                for _ in range(blocks):
                    self.wfile.write(chunk)
            else:
                self.send_bytes(config if self.path.endswith(cfg) else manifest)

        def do_POST(self):
            if self.headers.get("Authorization") != "Bearer destination":
                self.send_error(403)
                return
            if self.path.endswith(digest):
                # The uploader already verified its snapshot. Editing the layout now
                # must have no effect on the body observed by the receiving registry.
                source.write_bytes(b"edited")
            remaining = int(self.headers["Content-Length"])
            body = hashlib.sha256()
            while remaining:
                data = self.rfile.read(min(65536, remaining))
                if not data:
                    self.send_error(400)
                    return
                body.update(data)
                remaining -= len(data)
            received.append("sha256:" + body.hexdigest())
            self.send_bytes(b"")

        do_PUT = do_POST

    with HTTPServer(("127.0.0.1", 0), Registry) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        base = f"https://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            secret = tmp_path / "credentials"
            secret.write_bytes(b"user:pass")
            secret.chmod(0o600)
            report = pull_registry(
                base,
                "org/tools",
                "latest",
                layout,
                bearer_realm=base + "/token",
                bearer_service="registry",
                basic_file=secret,
            )
            assert exchanges == [
                ("Basic dXNlcjpwYXNz", {"service": ["registry"], "scope": ["repository:org/tools:pull"]})
            ]
            assert report["bytes_downloaded"] == length + len(manifest) + len(config)
            secret.write_bytes(b"destination")
            with pytest.raises(ImportErrorOCI):
                import_layout(layout, base, "pool", "tools", token_file=secret, max_layer_bytes=length - 1)
            assert not received
            result = import_layout(layout, base, "pool", "tools", token_file=secret, max_layer_bytes=length)
            assert result["blobs"] == 2
            assert received == [cfg, digest, report["root_digest"], report["root_digest"]]
            assert source.read_bytes() == b"edited"
        finally:
            server.shutdown()
            thread.join(5)
