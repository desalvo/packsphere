"""Read-only live smoke checks for a restored PackSphere deployment.

Never writes to application endpoints. Credentials are read only from protected files.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class _NoRedirect(HTTPRedirectHandler):
    """Never forward bearer tokens to another origin via HTTP redirects."""

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


_SAFE_OPENER = build_opener(_NoRedirect)

SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}\Z")


def _secret(path: str) -> str:
    """Read credentials from a stable private inode, never from an alias."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("Credential file must be a private regular file")
        if os.name == "posix" and before.st_mode & 0o077:
            raise ValueError("Credential file must not be accessible by group or others (chmod 600)")
        if not 0 < before.st_size <= 65536:
            raise ValueError("Credential file size is invalid")
        raw = bytearray()
        while len(raw) <= 65536:
            part = os.read(fd, min(8192, 65537 - len(raw)))
            if not part:
                break
            raw.extend(part)
        after = os.fstat(fd)
        if (
            len(raw) != before.st_size
            or len(raw) > 65536
            or (before.st_dev, before.st_ino, before.st_mtime_ns, before.st_ctime_ns, before.st_size, before.st_nlink)
            != (after.st_dev, after.st_ino, after.st_mtime_ns, after.st_ctime_ns, after.st_size, after.st_nlink)
        ):
            raise ValueError("Credential file changed during reading")
        current = os.lstat(path)
        if (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("Credential file replaced during reading")
        value = bytes(raw).decode("utf-8").strip()
        if not value:
            raise ValueError("Credential file is empty")
        return value
    finally:
        os.close(fd)


def _get(url: str, token: str | None = None, *, timeout: float = 10, method: str = "GET", data: bytes | None = None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, headers=headers, method=method, data=data)
    try:
        with _SAFE_OPENER.open(request, timeout=timeout) as response:  # nosec B310 - URL validated before use
            if response.status != 200:
                raise ValueError(f"unexpected HTTP {response.status}")
            payload = response.read(1024 * 1024 + 1)
            if len(payload) > 1024 * 1024:
                raise ValueError("Response exceeds maximum allowed size")
            return json.loads(payload)
    except HTTPError as exc:
        raise ValueError(f"HTTP {exc.code}") from exc
    except (URLError, OSError) as exc:
        raise ValueError("Network request failed") from exc


def run(
    base_url: str,
    *,
    token: str | None = None,
    username: str | None = None,
    password: str | None = None,
    tenant: str | None = None,
    timeout: float = 10,
    allow_http: bool = False,
    expected_revision: int | None = None,
) -> dict:
    parsed = urlsplit(base_url)
    if parsed.scheme not in ({"http", "https"} if allow_http else {"https"}):
        raise ValueError("HTTPS is required (use --allow-http for isolated local tests only)")
    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("Base URL must be an origin without credentials, path, query or fragment")
    if tenant is not None and not SLUG.fullmatch(tenant):
        raise ValueError("Invalid tenant slug")
    if token and (username or password):
        raise ValueError("Use either an access token or username/password, not both")
    if bool(username) != bool(password):
        raise ValueError("Username and password must be supplied together")
    if not token and not username:
        raise ValueError("Authenticated smoke checks require credentials")
    if not 0 < timeout <= 120:
        raise ValueError("Timeout must be between 0 and 120 seconds")
    if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 1):
        raise ValueError("Expected revision must be a positive integer")
    origin = base_url.rstrip("/")
    result = {"origin": origin, "checks": [], "ok": True}

    def check(name: str, path: str, *, auth: bool = False):
        try:
            body = _get(origin + path, token if auth else None, timeout=timeout)
            result["checks"].append({"name": name, "ok": True})
            return body
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            result["checks"].append({"name": name, "ok": False, "reason": str(exc)})
            result["ok"] = False
            return None

    health = check("health", "/healthz")
    if health is not None and (not isinstance(health, dict) or health.get("status") != "ok"):
        result["ok"] = False
        result["checks"][-1] = {"name": "health", "ok": False, "reason": "Unhealthy response"}
    info = check("release_info", "/api/info")
    if info is not None and (not isinstance(info, dict) or info.get("name") != "PackSphere"):
        result["ok"] = False
        result["checks"][-1] = {"name": "release_info", "ok": False, "reason": "Unexpected application identity"}
    if expected_revision is not None:
        actual = info.get("revision") if isinstance(info, dict) else None
        # API may encode revision as a string; require an exact positive decimal.
        if isinstance(actual, str) and actual.isdecimal():
            actual = int(actual)
        passed = type(actual) is int and actual == expected_revision
        result["checks"].append(
            {
                "name": "expected_revision",
                "ok": passed,
                **({} if passed else {"reason": "Deployment revision mismatch or unavailable"}),
            }
        )
        if not passed:
            result["ok"] = False
    if not token and username and password:
        try:
            data = json.dumps({"username": username, "password": password}).encode("utf-8")
            login = _get(origin + "/api/login", timeout=timeout, method="POST", data=data)
            token = login["access_token"]
            if not isinstance(token, str) or not token:
                raise ValueError("Missing access token")
            result["checks"].append({"name": "authentication", "ok": True})
        except (ValueError, TypeError, KeyError) as exc:
            result["checks"].append({"name": "authentication", "ok": False, "reason": str(exc)})
            result["ok"] = False
            return result
    identity = check("identity", "/api/me", auth=True)
    if identity is not None and (not isinstance(identity, dict) or not identity.get("username")):
        result["ok"] = False
        result["checks"][-1] = {"name": "identity", "ok": False, "reason": "Invalid identity response"}
    tenants = check("tenant_listing", "/api/tenants", auth=True)
    if tenants is not None and not isinstance(tenants, list):
        result["ok"] = False
        result["checks"][-1] = {"name": "tenant_listing", "ok": False, "reason": "Expected tenant list"}
    if tenant:
        if isinstance(tenants, list) and not any(isinstance(t, dict) and t.get("slug") == tenant for t in tenants):
            result["checks"].append(
                {"name": "tenant_access", "ok": False, "reason": "Tenant not present in authorized listing"}
            )
            result["ok"] = False
        else:
            artifacts = check("artifact_listing", "/api/tenants/" + quote(tenant, safe="") + "/artifacts", auth=True)
            if artifacts is not None and not isinstance(artifacts, list):
                result["ok"] = False
                result["checks"][-1] = {"name": "artifact_listing", "ok": False, "reason": "Expected artifact list"}
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--token-file")
    parser.add_argument("--username")
    parser.add_argument("--password-file")
    parser.add_argument("--tenant")
    parser.add_argument("--timeout", type=float, default=10)
    parser.add_argument("--allow-http", action="store_true")
    parser.add_argument("--expected-revision", type=int)
    args = parser.parse_args(argv)
    try:
        report = run(
            args.origin,
            token=_secret(args.token_file) if args.token_file else None,
            username=args.username,
            password=_secret(args.password_file) if args.password_file else None,
            tenant=args.tenant,
            timeout=args.timeout,
            allow_http=args.allow_http,
            expected_revision=args.expected_revision,
        )
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 2
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
