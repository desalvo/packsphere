"""Regression contracts for OCI no-side-effect previews and redirect-safe smoke."""

import os
import time
import uuid
from urllib.error import HTTPError
from urllib.request import Request

import pytest
from packsphere import post_restore_smoke as smoke
from packsphere.oci_maintenance import sweep


def test_oci_preview_never_creates_locks(tmp_path):
    uploads = tmp_path / "oci" / "1" / "demo" / "uploads"
    uploads.mkdir(parents=True)
    part = uploads / (str(uuid.uuid4()) + ".part")
    part.write_bytes(b"hello")
    old = time.time() - 90000
    os.utime(part, (old, old))
    before = {p.name for p in uploads.iterdir()}
    result = sweep(tmp_path, dry_run=True)
    assert result["eligible"] == 1
    assert result["deleted"] == 0
    assert {p.name for p in uploads.iterdir()} == before
    assert sweep(tmp_path, dry_run=False)["deleted"] == 1


def test_smoke_rejects_all_redirects():
    request = Request("https://packsphere.example/api/me", headers={"Authorization": "Bearer TEST"})
    assert smoke._NoRedirect().redirect_request(request, None, 302, "Found", {}, "https://other.example/") is None
    assert (
        smoke._NoRedirect().redirect_request(
            request, None, 307, "Temporary Redirect", {}, "https://packsphere.example/new"
        )
        is None
    )


def test_smoke_redirect_is_failure(monkeypatch):
    class RedirectOpener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 302, "Found", {"Location": "https://other.example/"}, None)

    monkeypatch.setattr(smoke, "_SAFE_OPENER", RedirectOpener())
    with pytest.raises(ValueError, match="HTTP 302"):
        smoke._get("https://packsphere.example/api/me", token="SECRET")
