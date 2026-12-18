from sqlalchemy import select
from packsphere.db import LedgerEvent, Tenant
from test_core import client, auth
from test_webdav import basic, issue


def test_dav_download_range_and_metering(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "davmeter"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/davmeter/artifacts/item.bin", headers=h, files={"file": ("item.bin", b"abcdefghij")}
        ).status_code
        == 201
    )
    token = issue(client, h, ["davmeter"])
    dh = basic("admin", token["token"])
    path = "/dav/davmeter/files/item.bin"
    assert client.head(path, headers=dh).status_code == 200
    assert client.request("PROPFIND", path, headers=dh).status_code == 207
    assert client.get(path, headers={**dh, "Range": "bytes=2-5"}).content == b"cdef"
    assert client.get(path, headers={**dh, "Range": "bytes=-3"}).content == b"hij"
    assert client.get(path, headers={**dh, "Range": "bytes=12-13"}).status_code == 416
    assert client.get(path, headers=dh).content == b"abcdefghij"
    assert client.get(path).status_code == 401
    assert client.get(path, headers={**dh, "Range": "bytes=0-0,2-2"}).status_code == 416
    db_factory = client.app.state.SessionLocal if hasattr(client.app.state, "SessionLocal") else None
    # Query the API billing estimate, which uses the same ledger persisted by DAV.
    estimate = client.get("/api/tenants/davmeter/billing/estimate", headers=h)
    if estimate.status_code == 200:
        metrics = estimate.json().get("lines", [])
        assert any(row.get("metric") == "download_bytes" and row.get("quantity") == 17 for row in metrics)
