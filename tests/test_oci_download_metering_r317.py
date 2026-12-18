"""Regressions for per-transfer OCI blob download metering (B10)."""

import hashlib
from sqlalchemy import select
from packsphere.db import LedgerEvent, Tenant
from test_core import auth, client  # noqa: F401


def test_oci_get_counts_distinct_transfers_but_not_head_or_denials(client, tmp_path):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "metered-oci"}).status_code in (200, 201)
    response = client.post(
        "/api/tenants/metered-oci/credentials",
        headers=headers,
        json={"label": "writer", "scope": "publish", "lifetime_minutes": 15},
    )
    token = response.json()["token"]
    bearer = {"Authorization": "Bearer " + token}
    body = b"count-the-blob" * 4
    digest = "sha256:" + hashlib.sha256(body).hexdigest()
    url = "/v2/metered-oci/example/blobs/" + digest
    assert (
        client.post("/v2/metered-oci/example/blobs/uploads/?digest=" + digest, headers=bearer, content=body).status_code
        == 201
    )
    assert client.head(url, headers=bearer).status_code == 200
    assert client.get(url, headers=bearer).content == body
    assert client.get(url, headers=bearer).content == body
    from packsphere.config import Settings
    from packsphere.db import make_engine

    engine = make_engine(Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}"))
    from sqlalchemy.orm import Session

    with Session(engine) as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "metered-oci"))
        events = db.scalars(
            select(LedgerEvent).where(LedgerEvent.tenant_id == tenant.id, LedgerEvent.kind == "download_bytes")
        ).all()
        assert len(events) == 2
        assert [event.quantity for event in events] == [len(body), len(body)]
