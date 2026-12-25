"""Contract checks for administration, evidence exports and read-only mounts."""

from unittest.mock import Mock
import importlib
from test_core import auth
from test_webdav import basic, issue
from ephemeral_credentials import TEST_PASSWORD


def test_billing_routes(client, monkeypatch):
    h = {**auth(client), "If-Match-Digest": "a" * 64}
    root = "/api/tenants/default/billing/"
    assert client.get("/api/billing/plans", headers=h).status_code == 200
    for route, mod, func in [
        ("reconciliation", "reconciliation", "reconcile"),
        ("statement.csv", "statement", "statement"),
        ("receipts/ledger", "receipt_ledger", "page"),
        ("portfolio", "portfolio", "portfolio"),
        ("portfolio/snapshot?include_evidence=true", "portfolio", "portfolio_snapshot"),
        ("audit", "audit", "audit_snapshot"),
        ("audit.csv", "audit", "audit_snapshot"),
    ]:
        response = client.get(root + route, headers=h)
        assert response.status_code == 200, (route, response.text)
        if ".csv" in route:
            assert "text/csv" in response.headers["content-type"]
        with monkeypatch.context() as patch:
            patch.setattr(
                importlib.import_module("packsphere.billing_" + mod), func, Mock(side_effect=ValueError("bad input"))
            )
            assert client.get(root + route, headers=h).status_code == (409 if mod == "portfolio" else 422)
    for method, route, mod, func in [
        ("GET", "review", "review", "history"),
        ("POST", "review?action=approve", "review", "transition"),
        ("GET", "receipts", "receipts", "reconcile"),
        ("POST", "receipts?reference=R1&amount_minor=50", "receipts", "record"),
        ("POST", "receipts/batch/preview", "receipts", "preview_batch"),
        ("POST", "receipts/batch", "receipts", "record_batch"),
        ("GET", "settlement", "settlement", "settlement"),
    ]:
        with monkeypatch.context() as patch:
            call = Mock(side_effect=[LookupError("missing"), ValueError("invalid"), {"ok": True}])
            patch.setattr(importlib.import_module("packsphere.billing_" + mod), func, call)
            for status in (404, 409, 200):
                r = client.request(method, root + "drafts/2/" + route, headers=h, json=[] if "batch" in route else None)
                assert r.status_code == status, (route, r.text)
            assert call.call_args.args[1:3] == (1, 2)


def test_admin_validation(client, monkeypatch):
    h = auth(client)
    admin = "/api/admin/"
    tenant = "/api/tenants/default/"

    def check(method, path, status, **kw):
        r = client.request(method, path, headers=h, **kw)
        assert r.status_code == status, (path, r.status_code, r.text)
        return r

    for path in ("backups/settings", "mirrors"):
        check("GET", admin + path, 200)
    check("GET", tenant + "credentials", 200)
    check("POST", admin + "reservations/cleanup", 200)
    for path in ["mirrors/jobs/999/report", "mirrors/jobs/999/download"]:
        check("GET", admin + path, 404)
    for path in ["mirrors/jobs/999/retry", "jobs/999/retry"]:
        check("POST", admin + path, 404)
    for path in [admin + "backups/999", "/api/me/dav-tokens/999", tenant + "credentials/999"]:
        check("DELETE", path, 404)
    check("POST", admin + "oci-replicas/unavailable/run", 422)
    from packsphere import oci_replica

    monkeypatch.setattr(oci_replica, "load_definition", Mock(return_value={}))
    check("POST", admin + "oci-replicas/active/run", 202)
    for path in ["audit", "audit/export"]:
        check("GET", admin + path, 422, params={"q": "x" * 1024})
    for opt in [dict(max_upload_bytes=10**14), dict(max_concurrent_jobs=200)]:
        check("PATCH", admin + "settings/limits", 422, json=opt)
    for limit in [2, 3]:
        check("PATCH", admin + "settings/limits", 200, json=dict(max_concurrent_jobs=limit))
    check("PATCH", admin + "users/999/quota", 404, json=dict(quota_bytes=1))
    check("PATCH", admin + "users/1/quota", 422, json=dict(quota_bytes=-1))
    check("POST", "/api/me/password", 422, json=dict(current_password=TEST_PASSWORD, new_password="x"))
    for data in [dict(lifetime_minutes=-1), dict(projects=["/"]), dict(protocol="invalid")]:
        check("POST", "/api/me/dav-tokens", 422, json=data)
    check("POST", "/api/tenants", 422, json=dict(slug="-"))
    check("POST", "/api/users", 422, json=dict(username="-", password="x"))
    check("POST", "/api/users", 409, json=dict(username="admin", password=TEST_PASSWORD))
    for role, code in [("invalid", 422), ("reader", 404)]:
        check("POST", tenant + "members", code, json=dict(role=role, username="missing"))
    check("POST", tenant + "members", 409, json=dict(role="reader", username="admin"))
    for name in ["bad.exe?visibility=bad", "x" * 251]:
        check("POST", tenant + "artifacts/" + name, 422, files=dict(file=("x", b"x")))
    pub = dict(project="lab", kind="apt", distribution="stable", artifact_names=["missing.deb"])
    for params, code in [({}, 404), ({"project": "/"}, 422), ({"artifact_names": []}, 422)]:
        check("POST", tenant + "publish", code, json={**pub, **params})
    check("GET", "/auth/token?service=bad", 400)


def test_mount_namespaces(client, tmp_path):
    h = basic("admin", issue(client, auth(client), ["default"], ["lab"])["token"])
    root = tmp_path / "storage"
    base = "/dav/default/"

    def listing(path, code=207):
        r = client.request("PROPFIND", base + path, headers=h)
        assert r.status_code == code, (path, r.text)
        return r.content

    for family in ["oci", "repositories"]:
        listing(family)
        top = root / family / "1"
        for project in ["lab", "other", ".hidden"]:
            (top / project).mkdir(exist_ok=True, parents=True)
        assert b"other" not in listing(family)
        for folder in ("other", ".hidden", "_lock"):
            listing(family + "/" + folder, 404)
    for route in [
        "oci/lab/tags/v1",
        "oci/lab/manifests/sha256/" + "b" * 64,
        "oci/lab/blobs/sha256/" + "c" * 64,
        "repositories/lab/dists/pkg",
    ]:
        p = root / route.replace("/lab/", "/1/lab/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"pkg")
        listing(route.rsplit("/", 1)[0])
        assert client.get(base + route, headers=h).content == b"pkg"
    for path in ["oci/lab/uploads", "files/absent", "bad", "oci/lab/tags/absent", "repositories/lab/no"]:
        listing(path, 404)
    assert client.request("OPTIONS", base, headers=h).status_code == 200
    assert client.request("PROPFIND", base, headers={**h, "Depth": "infinity"}).status_code == 400
    assert client.get(base + "files", headers=h).status_code == 405


def test_mirror_access_and_ci(client, tmp_path):
    from packsphere import mirror

    h = auth(client)
    admin = "/api/admin/mirrors"
    entry = dict(name="lab", tenant_slug="default", url="https://source.example/", protocol="https")
    for data in [{}, dict(mirrors=[dict(entry, protocol="invalid")])]:
        assert client.put(admin, headers=h, json=data).status_code == 422
    token = client.post("/api/tenants/default/credentials", headers=h, json=dict(label="lab")).json()["token"]
    service = basic("token", token)
    ci = {"Authorization": "Bearer " + token}
    pkg = "/repositories/mirrors/default/lab/"
    user = "/api/tenants/default/mirrors/lab/download/"
    for bad in [{"Authorization": "Basic !"}, basic("user", token)]:
        assert client.get(pkg + "pkg", headers=bad).status_code == 401

    def check(code, file="pkg"):
        for prefix, headers in [(pkg, service), (user, h)]:
            response = client.get(prefix + file, headers=headers)
            assert response.status_code == code, (response.text, prefix)

    check(404)
    assert client.put(admin, headers=h, json=dict(mirrors=[entry])).status_code == 200
    check(404)
    root = tmp_path / "storage/mirrors/lab"
    root.mkdir(exist_ok=True)
    pointer = root / "CURRENT"
    pointer.write_text("broken")
    check(409)
    snapshot = "snapshot-" + "a" * 32
    pointer.write_text(snapshot)
    check(409)
    folder = root / snapshot
    folder.mkdir()
    (folder / "pkg").write_bytes(b"data")
    mirror._atomic_json(root / ("inventory-" + "a" * 32 + ".json"), mirror.snapshot_inventory(folder))
    check(404, "missing")
    check(422, "bad%5Cpath")
    check(200)
    for name, content, status in [
        ("x" * 251, b"x", 422),
        ("bad?visibility=bad", b"x", 422),
        ("big", b"x" * 11000, 413),
        ("zero", b"", 201),
        ("private.deb?visibility=private", b"x", 201),
    ]:
        r = client.post("/api/ci/default/artifacts/" + name, headers=ci, files={"file": ("x", content)})
        assert r.status_code == status, r.text
    for changes, code in [(dict(project="/"), 422), (dict(artifact_names=["absent"]), 404), ({}, 422)]:
        body = dict(kind="apt", project="lab", distribution="lab", artifact_names=["private.deb"])
        assert client.post("/api/ci/default/publish", headers=ci, json={**body, **changes}).status_code == code
    (tmp_path / "storage/oci/1/demo").mkdir(parents=True, exist_ok=True)
    assert client.get("/auth/token?scope=repository:default/demo:pull").status_code == 200
    assert client.get("/auth/token", headers={"Authorization": "Basic !"}).status_code == 401
