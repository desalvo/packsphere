"""Audit security regression matrix for hostile path and search input."""

from datetime import datetime, timezone, timedelta
import pytest
from test_core import client, auth
from packsphere.audit import clean_resource, validate_filters


@pytest.mark.parametrize("text", [f"/api/token-{n}/download?access_token=secret-{n}" for n in range(60)])
def test_never_log_query_or_credentials_in_resource(text):
    cleaned = clean_resource(text)
    assert "secret-" not in cleaned
    assert "token-" not in cleaned
    assert "?" not in cleaned
    assert "[redacted]" in cleaned


@pytest.mark.parametrize("text", [f"/api/secret-{n}/endpoint#credential={n}" for n in range(50)])
def test_never_log_fragment_or_secret_segment(text):
    cleaned = clean_resource(text)
    assert "#credential" not in cleaned
    assert "secret-" not in cleaned


@pytest.mark.parametrize(
    "field,value",
    [
        ("outcome", "oops"),
        ("outcome", "SUCCESS"),
        ("action", "a" * 81),
        ("q", "x" * 101),
        ("since", datetime(2026, 1, 1)),
        ("until", datetime(2026, 1, 1)),
    ],
)
def test_invalid_audit_filters(field, value):
    with pytest.raises(ValueError):
        validate_filters(**{field: value})


def test_audit_date_range_and_summary_admin_only(client):
    headers = auth(client)
    assert client.get("/api/admin/audit/summary", headers=headers).status_code == 200
    result = client.get("/api/admin/audit/summary", headers=headers).json()
    assert result["total"] == sum(result["by_outcome"].values())
    assert client.get("/api/admin/audit/summary").status_code == 401
    for path in ["/api/admin/audit", "/api/admin/audit/export", "/api/admin/audit/summary"]:
        assert client.get(path + "?outcome=invalid", headers=headers).status_code == 422
        assert (
            client.get(
                path + "?since=2026-01-03T00:00:00%2B00:00&until=2026-01-01T00:00:00%2B00:00", headers=headers
            ).status_code
            == 422
        )
