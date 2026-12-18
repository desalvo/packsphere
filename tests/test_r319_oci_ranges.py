"""OCI partial requests account only yielded bytes and HEAD never charges."""

import hashlib
from sqlalchemy import select
from packsphere.db import LedgerEvent, Tenant
from test_core import auth, client  # noqa: F401


def test_oci_partial_get_and_head(client, tmp_path):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "oci-r319"}).status_code == 201
    response = client.post(
        "/api/tenants/oci-r319/credentials",
        headers=h,
        json={"label": "writer", "scope": "publish", "lifetime_minutes": 15},
    )
    bearer = {"Authorization": "Bearer " + response.json()["token"]}
    data = b"abcdefghijklmnop"
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    url = "/v2/oci-r319/demo/blobs/" + digest
    assert (
        client.post("/v2/oci-r319/demo/blobs/uploads/?digest=" + digest, headers=bearer, content=data).status_code
        == 201
    )
    for spec, expected in [("bytes=2-5", b"cdef"), ("bytes=-3", b"nop"), ("bytes=14-", b"op")]:
        result = client.get(url, headers={**bearer, "Range": spec})
        assert result.status_code == 206
        assert result.content == expected
        assert result.headers["content-length"] == str(len(expected))
        assert result.headers["accept-ranges"] == "bytes"
    assert client.head(url, headers={**bearer, "Range": "bytes=1-2"}).status_code == 206
    for invalid in ("bytes=99-", "bytes=5-2", "bytes=1-3,5-7", "bytes=-0"):
        result = client.get(url, headers={**bearer, "Range": invalid})
        assert result.status_code == 416
        assert result.headers["content-range"] == f"bytes */{len(data)}"
    from packsphere.config import Settings
    from packsphere.db import make_engine
    from sqlalchemy.orm import Session

    engine = make_engine(Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}"))
    with Session(engine) as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "oci-r319"))
        events = db.scalars(
            select(LedgerEvent).where(LedgerEvent.tenant_id == tenant.id, LedgerEvent.kind == "download_bytes")
        ).all()
        assert sorted(event.quantity for event in events) == [2, 3, 4]
