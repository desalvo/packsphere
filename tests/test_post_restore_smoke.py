import json
import pytest
from packsphere import post_restore_smoke as smoke


def test_live_smoke_read_only(monkeypatch):
    called = []

    def fake(url, token=None, **kwargs):
        called.append((url, kwargs.get("method", "GET"), bool(token)))
        if url.endswith("/healthz"):
            return {"status": "ok"}
        if url.endswith("/api/info"):
            return {"name": "PackSphere"}
        if url.endswith("/api/me"):
            return {"username": "admin"}
        if url.endswith("/api/tenants"):
            return [{"slug": "demo"}]
        if url.endswith("/artifacts"):
            return [{"name": "file"}]
        raise ValueError("Unexpected path")

    monkeypatch.setattr(smoke, "_get", fake)
    report = smoke.run("https://packsphere.example", token="test", tenant="demo")
    assert report["ok"]
    assert len(report["checks"]) == 5
    assert all(method == "GET" for _, method, _ in called)
    assert all("/admin/" not in url for url, _, _ in called)


def test_login_flow(monkeypatch):
    def fake(url, token=None, **kwargs):
        if url.endswith("/api/login"):
            assert kwargs["method"] == "POST"
            assert json.loads(kwargs["data"]) == {"username": "admin", "password": "secret"}
            return {"access_token": "temporary"}
        return (
            {"status": "ok"}
            if url.endswith("/healthz")
            else {"name": "PackSphere"}
            if url.endswith("/api/info")
            else {"username": "admin"}
            if url.endswith("/api/me")
            else []
        )

    monkeypatch.setattr(smoke, "_get", fake)
    assert smoke.run("https://localhost", username="admin", password="secret")["ok"]


@pytest.mark.parametrize(
    "origin",
    [
        "http://example.com",
        "https://user:pass@example.com",
        "https://example.com/path",
        "https://example.com?token=secret",
        "file:///etc/passwd",
    ],
)
def test_reject_bad_origins(origin):
    with pytest.raises(ValueError):
        smoke.run(origin, token="dummy")


@pytest.mark.parametrize("slug", ["../admin", "bad/slug", "", "a" * 101])
def test_reject_bad_tenant(slug):
    with pytest.raises(ValueError):
        smoke.run("https://example.com", token="dummy", tenant=slug)


def test_credential_permissions(tmp_path):
    p = tmp_path / "token"
    p.write_text("secret")
    p.chmod(0o644)
    with pytest.raises(ValueError):
        smoke._secret(str(p))
    p.chmod(0o600)
    assert smoke._secret(str(p)) == "secret"


def test_failure_visible(monkeypatch):
    def fake(url, *args, **kw):
        if url.endswith("healthz"):
            raise ValueError("HTTP 503")
        if url.endswith("/api/info"):
            return {"name": "PackSphere"}
        if url.endswith("/api/me"):
            return {"username": "admin"}
        return []

    monkeypatch.setattr(smoke, "_get", fake)
    report = smoke.run("https://example.com", token="dummy")
    assert not report["ok"]
    assert report["checks"][0]["reason"] == "HTTP 503"
