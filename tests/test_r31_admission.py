from datetime import timedelta
import pytest
from test_core import client, auth  # noqa: F401
from test_reservations import session  # noqa: F401
from packsphere.reservations import reserve, transition, ReservationError, utcnow


def test_invalid_reservations_and_expired_replay(session):
    for amount in (101 * 1024**3, True, -1, 0):
        with pytest.raises(ReservationError):
            reserve(session, 1, 1, amount, "too-big")
    for key in ("bad\nkey", "\x00", ""):
        with pytest.raises(ReservationError):
            reserve(session, 1, 1, 1, key)
    for ttl in (True, 29, 86401, 1800.0):
        with pytest.raises(ReservationError):
            reserve(session, 1, 1, 1, "badttl", ttl)
    early = utcnow() - timedelta(days=1)
    r = reserve(session, 1, 1, 12, "expired-replay", now=early, ttl_seconds=30)
    with pytest.raises(ReservationError, match="expired"):
        reserve(session, 1, 1, 12, "expired-replay", now=utcnow())
    assert r.state == "expired"


def test_upload_admission_releases_space_and_handles_errors(client):
    headers = auth(client)
    assert client.post("/api/tenants", headers=headers, json={"slug": "quota31"}).status_code == 201

    def upload(name, payload):
        return client.post("/api/tenants/quota31/artifacts/" + name, headers=headers, files={"file": ("x", payload)})

    assert upload("empty", b"").status_code == 422
    assert upload("large", b"X" * 10001).status_code == 413
    assert upload("ok", b"valid").status_code == 201
    assert upload("ok", b"valid").status_code == 409
    rows = client.get("/api/tenants/quota31/reservations", headers=headers).json()
    assert len(rows) == 1 and rows[0]["state"] == "committed" and rows[0]["bytes"] == 5
    assert client.get("/api/tenants/quota31/reservations/stats", headers=headers).json()["reserved_bytes"] == 0
    assert client.get("/files/quota31/ok", headers=headers).content == b"valid"


def test_reserved_space_blocks_regular_upload(client, tmp_path):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "admission31"}).status_code == 201
    # Set a small tenant quota and reserve most of it before a real upload.
    from packsphere.db import Tenant
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    with Session(engine) as db:
        row = db.query(Tenant).filter_by(slug="admission31").one()
        row.quota_bytes = 12
        db.commit()
    res = client.post(
        "/api/tenants/admission31/reservations", headers=h, json={"bytes": 9, "key": "held", "ttl_seconds": 1800}
    )
    assert res.status_code == 201, res.text
    denied = client.post("/api/tenants/admission31/artifacts/large", headers=h, files={"file": ("a", b"1234")})
    assert denied.status_code == 413, denied.text
    assert client.delete("/api/tenants/admission31/reservations/" + res.json()["id"], headers=h).status_code == 200
    allowed = client.post("/api/tenants/admission31/artifacts/large", headers=h, files={"file": ("a", b"1234")})
    assert allowed.status_code == 201, allowed.text
