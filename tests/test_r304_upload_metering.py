"""Regression: accepted uploads are metered once with an atomic outbox."""

from test_core import client, auth  # noqa: F401
from packsphere.db import LedgerEvent, OutboxEvent
from packsphere.outbox import validate_usage_event
from sqlalchemy import select, create_engine
from sqlalchemy.orm import Session


def test_user_upload_posts_billable_event_and_outbox(client, tmp_path):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "autometer"}).status_code == 201
    result = client.post("/api/tenants/autometer/artifacts/a", headers=h, files={"file": ("a", b"1234567")})
    assert result.status_code == 201, result.text
    assert (
        client.post("/api/tenants/autometer/artifacts/a", headers=h, files={"file": ("a", b"1234567")}).status_code
        == 409
    )
    estimate = client.get("/api/tenants/autometer/billing/estimate?plan=developer", headers=h).json()
    assert next(line for line in estimate["lines"] if line["metric"] == "upload_bytes")["quantity"] == 7
    with Session(create_engine(f"sqlite:///{tmp_path / 'test.db'}")) as db:
        events = db.scalars(select(LedgerEvent).where(LedgerEvent.kind == "upload_bytes")).all()
        outbox = db.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "usage.recorded")).all()
        assert len(events) == len(outbox) == 1
        validate_usage_event(db, outbox[0])


def test_rejected_upload_has_no_metering(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "rejectmeter"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/rejectmeter/artifacts/too-big", headers=h, files={"file": ("big", b"a" * 10001)}
        ).status_code
        == 413
    )
    estimate = client.get("/api/tenants/rejectmeter/billing/estimate?plan=developer", headers=h).json()
    assert next(line for line in estimate["lines"] if line["metric"] == "upload_bytes")["quantity"] == 0


def test_ci_upload_is_metered_and_read_scope_is_denied(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "cimeter"}).status_code == 201
    for scope, code in [("read", 403), ("upload", 201)]:
        issued = client.post(
            "/api/tenants/cimeter/credentials", headers=h, json={"label": scope, "scope": scope, "lifetime_minutes": 15}
        )
        assert issued.status_code == 201
        cred = {"Authorization": "Bearer " + issued.json()["token"]}
        result = client.post(f"/api/ci/cimeter/artifacts/{scope}", headers=cred, files={"file": ("a", b"12345")})
        assert result.status_code == code, result.text
    estimate = client.get("/api/tenants/cimeter/billing/estimate?plan=developer", headers=h).json()
    assert next(line for line in estimate["lines"] if line["metric"] == "upload_bytes")["quantity"] == 5


def test_file_download_metering_counts_successful_stream(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "downmeter"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/downmeter/artifacts/a", headers=h, files={"file": ("a", b"transfer-bytes")}
        ).status_code
        == 201
    )
    assert client.get("/files/downmeter/a", headers=h).content == b"transfer-bytes"
    assert client.get("/files/downmeter/a", headers=h).content == b"transfer-bytes"
    estimate = client.get("/api/tenants/downmeter/billing/estimate?plan=developer", headers=h).json()
    assert next(line for line in estimate["lines"] if line["metric"] == "download_bytes")["quantity"] == 28


def test_private_download_denied_does_not_meter(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "downprivate"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/downprivate/artifacts/a?visibility=private",
            headers=h,
            files={"file": ("a", b"private-bytes")},
        ).status_code
        == 201
    )
    assert client.get("/files/downprivate/a").status_code in (401, 403)
    estimate = client.get("/api/tenants/downprivate/billing/estimate?plan=developer", headers=h).json()
    assert next(line for line in estimate["lines"] if line["metric"] == "download_bytes")["quantity"] == 0
