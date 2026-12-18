"""End-to-end coverage for the three atomic audit mutation paths in r272."""
from test_core import client, auth


def test_audit_settings_and_purge_record_business_events(client):
    headers = auth(client)
    response = client.patch('/api/admin/audit/settings', headers=headers,
                            json={'retention_days': 20, 'page_size': 25})
    assert response.status_code == 200, response.text
    assert response.json()['retention_days'] == 20
    response = client.post('/api/admin/audit/purge?dry_run=false&keep_latest=100000', headers=headers)
    assert response.status_code == 200, response.text
    audit = client.get('/api/admin/audit?page_size=100', headers=headers)
    assert audit.status_code == 200
    actions = [row['action'] for row in audit.json()['records']]
    assert 'admin.audit.settings.update' in actions
    assert 'admin.audit.purge' in actions


def test_audit_settings_failed_validation_does_not_change_configuration(client):
    headers = auth(client)
    assert client.patch('/api/admin/audit/settings', headers=headers,
                        json={'retention_days': 0}).status_code == 422
    assert client.get('/api/admin/audit/settings', headers=headers).json()['retention_days'] == 365
