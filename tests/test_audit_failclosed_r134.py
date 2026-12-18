"""Security audit fail-closed preflight contract."""

from unittest.mock import Mock
import pytest
from packsphere.audit import requires_durable_preflight, durable_preflight


@pytest.mark.parametrize(
    "method,path,expected",
    [
        ("POST", "/api/admin/settings", True),
        ("DELETE", "/api/admin/users/3", True),
        ("POST", "/api/tenants", True),
        ("POST", "/api/tenants/demo/credentials", True),
        ("PATCH", "/api/me/password", True),
        ("GET", "/api/admin/audit", False),
        ("POST", "/api/tenants/demo/artifacts/x", True),
        ("POST", "/api/login", False),
    ],
)
def test_gate_scope(method, path, expected):
    assert requires_durable_preflight(method, path) is expected


def test_preflight_commits_audit_intent():
    db = Mock()
    durable_preflight(db, method="DELETE", resource="/api/admin/users/3", request_id="request-1")
    assert db.add.call_count == 1
    assert db.commit.call_count == 1
    record = db.add.call_args.args[0]
    assert record.action == "security.preflight"
    assert record.request_id == "request-1"


def test_preflight_propagates_database_error():
    db = Mock()
    db.commit.side_effect = RuntimeError("unavailable")
    with pytest.raises(RuntimeError, match="unavailable"):
        durable_preflight(db, method="POST", resource="/api/admin/settings", request_id="x")


def test_regular_reads_have_no_preflight():
    db = Mock()
    durable_preflight(db, method="GET", resource="/api/admin/audit", request_id="x")
    db.add.assert_not_called()
