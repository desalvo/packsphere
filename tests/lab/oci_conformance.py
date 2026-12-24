"""Run OCI Distribution 1.1.1 against a private, disposable loopback instance only."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time

from defusedxml.ElementTree import parse
import httpx
import pytest
import uvicorn

from packsphere.app import create_app
from packsphere.config import Settings
from test_oci_tls_transfer import local_tls


# Pinned suite, with both push and pull setup enabled, mount fallback and protected blobs.
CATEGORIES = {"Pull": 24, "Push": 29, "Content Discovery": 16, "Content Management": 10}
EXPECTED_SKIPS = {
    "Pull Setup Get tag name from environment",
    "Push Cross-Repository Blob Mount GET request to test digest within cross-mount namespace should return 200",
    "Push Cross-Repository Blob Mount Cross-mounting without from, and automatic content discovery enabled should return a 201",
    "Push Cross-Repository Blob Mount Cross-mounting without from, and automatic content discovery disabled should return a 202",
    "Content Discovery Setup Populate registry with test tags (no push)",
    "Content Management Blob delete GET request to deleted blob URL should yield 404 response",
}


def evidence(junit, output, binary, code):
    """Emit only test names and states. Upstream debug logs can contain credentials."""
    cases = []
    counts = {name: Counter() for name in CATEGORIES}
    skipped = Counter()
    for case in parse(junit).iter("testcase"):
        title = case.attrib["name"]
        state = case.attrib["status"]
        if case.find("failure") is not None or case.find("error") is not None:
            state = "failed"
        if title == "html custom reporter" and state == "passed":
            continue
        prefix = "OCI Distribution Conformance Tests "
        category = next((name for name in CATEGORIES if title.startswith(prefix + name + " ")), None)
        if category is None:
            raise ValueError("Unexpected OCI conformance test")
        title = title.removeprefix(prefix)
        cases.append({"name": title, "status": state})
        counts[category][state] += 1
        if state == "skipped":
            skipped[title] += 1
        if state != "passed":
            print(state, title)
    complete = skipped == Counter(EXPECTED_SKIPS) and all(
        summary.total() == CATEGORIES[name] and set(summary) <= {"passed", "skipped"}
        for name, summary in counts.items()
    )
    result = {
        "suite": "opencontainers/distribution-spec v1.1.1",
        "upstream_commit": "a139cc423184af6078077b9b7ee336eddbd03f8f",
        "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "source_sha": os.getenv("GITHUB_SHA"),
        "run_id": os.getenv("GITHUB_RUN_ID"),
        "completed": datetime.now(timezone.utc).isoformat(),
        "return_code": code,
        "passed": code == 0 and complete,
        "counts": counts,
        "cases": cases,
    }
    text = json.dumps(result, indent=2)
    (output / "conformance.json").write_text(text + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}))
    return 0 if result["passed"] else 1


def run(binary, output, root):
    password = secrets.token_urlsafe(34)
    with pytest.MonkeyPatch.context() as patch, socket.socket() as sock:
        for key in list(os.environ):
            if key.startswith("PACKSPHERE_"):
                patch.delenv(key)
        local_tls(root, patch)
        ca = root / "cert.pem"
        sock.bind(("127.0.0.1", 0))
        url = f"https://127.0.0.1:{sock.getsockname()[1]}"
        settings = Settings(
            database_url=f"sqlite:///{root / 'db'}",
            storage_root=str(root / "storage"),
            public_base_url=url,
            bootstrap_user="admin",
            bootstrap_password=password,
            jwt_secret=secrets.token_urlsafe(48),
        )
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(settings), ssl_certfile=str(ca), ssl_keyfile=str(root / "private.pem"), log_level="warning"
            )
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            until = time.monotonic() + 30
            while thread.is_alive() and not server.started and time.monotonic() < until:
                time.sleep(0.05)
            if not server.started:
                raise RuntimeError("Private registry did not start")
            with httpx.Client(
                base_url=url, trust_env=False, timeout=30, verify=ssl.create_default_context(cafile=str(ca))
            ) as client:
                login = client.post("/api/login", json={"username": "admin", "password": password}).raise_for_status()
                headers = {"Authorization": "Bearer " + login.json()["access_token"]}
                client.post("/api/tenants", headers=headers, json={"slug": "demo"}).raise_for_status()
                for name in ("tools", "other"):
                    client.put(
                        f"/api/oci/demo/{name}/visibility", headers=headers, json={"visibility": "private"}
                    ).raise_for_status()
            env = {
                "HOME": str(root),
                "SSL_CERT_FILE": str(ca),
                "NO_PROXY": "127.0.0.1",
                "OCI_ROOT_URL": url,
                "OCI_NAMESPACE": "demo/tools",
                "OCI_CROSSMOUNT_NAMESPACE": "demo/other",
                "OCI_AUTOMATIC_CROSSMOUNT": "0",
                "OCI_USERNAME": "admin",
                "OCI_PASSWORD": password,
                "OCI_TEST_PULL": "1",
                "OCI_TEST_PUSH": "1",
                "OCI_TEST_CONTENT_DISCOVERY": "1",
                "OCI_TEST_CONTENT_MANAGEMENT": "1",
                "OCI_DELETE_MANIFEST_BEFORE_BLOBS": "1",
                "OCI_HIDE_SKIPPED_WORKFLOWS": "0",
                "OCI_REPORT_DIR": str(root),
            }
            result = subprocess.run(  # noqa: S603 - pinned upstream binary on temporary loopback registry
                [str(binary), "-ginkgo.no-color"], env=env, cwd=root, capture_output=True, timeout=480
            )
            # Keep raw upstream debug output (headers, tokens, local paths) inside the ephemeral lab.
            if not (root / "junit.xml").is_file():
                raise RuntimeError(f"No upstream JUnit report. Process exit code {result.returncode}")
            return evidence(root / "junit.xml", output, binary, result.returncode)
        finally:
            server.should_exit = True
            thread.join(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as name:
        return run(args.binary.resolve(strict=True), args.output.resolve(), Path(name))


if __name__ == "__main__":
    raise SystemExit(main())
