"""B10: file partial transfers and HEAD must respect authorization and metering."""

from sqlalchemy import select
from packsphere.db import LedgerEvent, Tenant
from test_core import client, auth  # noqa: F401


def test_file_ranges_and_metering(client, tmp_path):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "r318range"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/r318range/artifacts/demo?visibility=public",
            headers=h,
            files={"file": ("demo", b"abcdefghij")},
        ).status_code
        == 201
    )
    url = "/files/r318range/demo"
    assert client.head(url).status_code == 200
    assert client.head(url).headers["content-length"] == "10"
    r = client.get(url, headers={"Range": "bytes=2-5"})
    assert (r.status_code, r.content, r.headers["content-range"]) == (206, b"cdef", "bytes 2-5/10")
    assert client.get(url, headers={"Range": "bytes=-3"}).content == b"hij"
    assert client.get(url, headers={"Range": "bytes=8-"}).content == b"ij"
    for spec in ["bytes=30-40", "bytes=5-2", "bytes=0-1,4-6", "bytes=-0"]:
        assert client.get(url, headers={"Range": spec}).status_code == 416
    assert client.head(url, headers={"Range": "bytes=0-2"}).status_code == 206
    from packsphere.config import Settings
    from packsphere.db import make_engine
    from sqlalchemy.orm import Session

    engine = make_engine(Settings(database_url=f"sqlite:///{tmp_path / 'test.db'}"))
    with Session(engine) as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "r318range"))
        rows = db.scalars(
            select(LedgerEvent).where(LedgerEvent.tenant_id == tenant.id, LedgerEvent.kind == "download_bytes")
        ).all()
        assert sorted(row.quantity for row in rows) == [2, 3, 4]


def test_private_range_denied(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "r318private"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/r318private/artifacts/demo", headers=h, files={"file": ("demo", b"top-secret")}
        ).status_code
        == 201
    )
    assert client.get("/files/r318private/demo", headers={"Range": "bytes=0-1"}).status_code == 401
    assert client.head("/files/r318private/demo").status_code == 401
