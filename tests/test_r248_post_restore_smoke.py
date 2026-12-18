import json
import os
import pytest
from packsphere import post_restore_smoke as smoke


def test_revision_gate_accepts_string_revision(monkeypatch):
    def fetch(url, token=None, **kw):
        if url.endswith("/healthz"):
            return {"status": "ok"}
        if url.endswith("/api/info"):
            return {"name": "PackSphere", "revision": "248"}
        if url.endswith("/api/me"):
            return {"username": "operator"}
        if url.endswith("/api/tenants"):
            return []
        raise AssertionError(url)

    monkeypatch.setattr(smoke, "_get", fetch)
    assert smoke.run("https://example.test", token="a", expected_revision=248)["ok"]
    report = smoke.run("https://example.test", token="a", expected_revision=249)
    assert not report["ok"]
    assert next(c for c in report["checks"] if c["name"] == "expected_revision")["ok"] is False


def test_revision_gate_missing_revision_blocks(monkeypatch):
    monkeypatch.setattr(
        smoke,
        "_get",
        lambda u, *a, **kw: (
            {"status": "ok"}
            if u.endswith("healthz")
            else {"name": "PackSphere"}
            if u.endswith("/api/info")
            else {"username": "a"}
            if u.endswith("/api/me")
            else []
        ),
    )
    assert not smoke.run("https://example.test", token="a", expected_revision=248)["ok"]
    for value in [0, -1, True, "248"]:
        with pytest.raises(ValueError):
            smoke.run("https://example.test", token="a", expected_revision=value)


def test_secret_rejects_aliases_and_large_input(tmp_path):
    p = tmp_path / "token"
    p.write_text("abc")
    p.chmod(0o600)
    assert smoke._secret(str(p)) == "abc"
    q = tmp_path / "other"
    os.link(p, q)
    with pytest.raises(ValueError):
        smoke._secret(str(p))
    os.unlink(q)
    q.symlink_to(p)
    with pytest.raises((ValueError, OSError)):
        smoke._secret(str(q))
    p.write_bytes(b"x" * 65537)
    with pytest.raises(ValueError):
        smoke._secret(str(p))


def test_smoke_cli_revision_report(monkeypatch, capsys):
    monkeypatch.setattr(smoke, "_secret", lambda _: "key")
    monkeypatch.setattr(smoke, "run", lambda *a, **k: {"ok": k["expected_revision"] == 248})
    assert smoke.main(["https://example.test", "--token-file", "dummy", "--expected-revision", "248"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert smoke.main(["https://example.test", "--token-file", "dummy", "--expected-revision", "249"]) == 2
