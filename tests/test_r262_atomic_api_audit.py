"""Exercise atomic audit across several administrative business transactions."""

from test_core import client, auth


def test_tenant_user_membership_and_credential_audit(client):
    h = auth(client)
    assert (
        client.post(
            "/api/users", headers=h, json={"username": "guest262", "password": "VerySecurePassword123!"}
        ).status_code
        == 201
    )
    assert client.post("/api/tenants", headers=h, json={"slug": "audit262"}).status_code == 201
    assert (
        client.post(
            "/api/tenants/audit262/members", headers=h, json={"username": "guest262", "role": "reader"}
        ).status_code
        == 201
    )
    c = client.post(
        "/api/tenants/audit262/credentials", headers=h, json={"label": "test", "scope": "read", "lifetime_minutes": 60}
    )
    assert c.status_code == 201, c.text
    assert client.delete(f"/api/tenants/audit262/credentials/{c.json()['id']}", headers=h).status_code == 200
    for action in (
        "admin.user.create",
        "tenant.create",
        "tenant.member.add",
        "tenant.credential.issue",
        "tenant.credential.revoke",
    ):
        result = client.get("/api/admin/audit", headers=h, params={"action": action})
        assert result.status_code == 200, result.text
        assert result.json()["total"] >= 1, action


def test_reservation_transitions_have_atomic_audit(client):
    h = auth(client)
    assert client.post("/api/tenants", headers=h, json={"slug": "reserve262"}).status_code == 201
    r = client.post(
        "/api/tenants/reserve262/reservations", headers=h, json={"bytes": 50, "key": "reserve262", "ttl_seconds": 1800}
    )
    assert r.status_code == 201, r.text
    assert client.post(f"/api/tenants/reserve262/reservations/{r.json()['id']}/commit", headers=h).status_code == 200
    for action in ("storage.reservation.create", "storage.reservation.commit"):
        result = client.get("/api/admin/audit", headers=h, params={"action": action})
        assert result.status_code == 200
        assert result.json()["total"] >= 1, action
