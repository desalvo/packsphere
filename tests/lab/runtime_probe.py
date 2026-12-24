"""Authenticated network probe for isolated container and Kubernetes CI instances."""

import json
import os
from pathlib import Path
import sys
import time
from http.client import HTTPConnection, HTTPException

PAYLOAD = b"private rc payload"
ROOT = Path(__file__).resolve().parents[2]


def check(value, label):
    if not value:
        raise ValueError(label)


def exercise(port, seed):
    def request(path, data=None, headers=None, status=200):
        conn = HTTPConnection("127.0.0.1", port, timeout=6)
        try:
            conn.request("GET" if data is None else "POST", path, body=data, headers=headers or {})
            with conn.getresponse() as result:
                check(result.status == status, f"HTTP {result.status} on {path}")
                return result.read()
        finally:
            conn.close()

    for _ in range(60):
        try:
            if json.loads(request("/readyz"))["status"] == "ready":
                break
        except (HTTPException, OSError, ValueError):
            pass
        time.sleep(1)
    else:
        raise RuntimeError("runtime not ready")
    info = json.loads(request("/api/info"))
    for name in ("version", "revision", "release_channel"):
        check(info[name] == (ROOT / name.upper()).read_text().strip(), "wrong " + name)
    credentials = {"username": "admin", "password": os.environ["PACKSPHERE_BOOTSTRAP_PASSWORD"]}
    mime = {"Content-Type": "application/json"}
    login = json.loads(request("/api/login", json.dumps(credentials).encode(), mime))
    auth = {"Authorization": "Bearer " + login["access_token"]}
    if seed:
        request("/api/tenants", b'{"slug":"rcprobe"}', auth | mime, 201)
        body = (
            b'--probe\r\nContent-Disposition: form-data; name="file"; filename="probe"\r\n\r\n'
            + PAYLOAD
            + b"\r\n--probe--\r\n"
        )
        request(
            "/api/tenants/rcprobe/artifacts/probe",
            body,
            auth | {"Content-Type": "multipart/form-data; boundary=probe"},
            201,
        )
    path = "/files/rcprobe/probe"
    request(path, status=401)
    check(request(path, headers=auth | {"Range": "bytes=1-4"}, status=206) == PAYLOAD[1:5], "range")
    check(request(path, headers=auth) == PAYLOAD, "payload")
    for _ in range(20):
        usage = json.loads(request("/api/tenants/rcprobe/usage", headers=auth))
        if usage["ledger_totals"].get("download_bytes") == (len(PAYLOAD) + 4) * (1 if seed else 2):
            break
        time.sleep(0.25)
    else:
        raise ValueError("incorrect network metering")
    check(
        usage["storage_bytes"] == usage["upload_bytes"] == usage["ledger_totals"]["upload_bytes"] == len(PAYLOAD),
        "usage",
    )
    print("Private upload, access control, Range, full read and usage passed", "initial" if seed else "after restart")


if __name__ == "__main__":
    check(sys.argv[2] in ("seed", "recover"), "unknown phase")
    exercise(int(sys.argv[1]), sys.argv[2] == "seed")
