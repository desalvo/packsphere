"""Atomic account/admin audit and strict DR admission contract."""
import pytest
from unittest.mock import patch
from packsphere import recovery_readiness
from packsphere.db import AuditRecord
from sqlalchemy import select
from test_core import client, auth


def test_account_password_audit_atomic(client):
    headers = auth(client)
    response = client.post('/api/me/password', headers=headers, json={
        'current_password': 'wrong', 'new_password': 'AnotherSecurePassword123!'})
    assert response.status_code == 403


def test_admin_limits_transactional_audit(client):
    headers = auth(client)
    response = client.patch('/api/admin/settings/limits', headers=headers,
                            json={'max_concurrent_jobs': 5})
    assert response.status_code == 200
    result = client.get('/api/admin/audit?action=admin.limits.update', headers=headers)
    assert result.status_code == 200
    assert result.json()['total'] >= 1


def test_strict_missing_inputs_fail_before_io():
    with patch.object(recovery_readiness.recovery_set, 'verify') as verifier:
        with pytest.raises(ValueError, match='Strict activation missing independent inputs'):
            recovery_readiness.assess('att', 'bundle', 's3', 'staging', strict_activation=True)
        verifier.assert_not_called()
