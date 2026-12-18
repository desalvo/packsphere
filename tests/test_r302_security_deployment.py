"""r302: CI privileges, nullable quotas, dynamic OCI limits and distribution manifests."""
import hashlib
from pathlib import Path

from test_core import auth, client  # noqa: F401


def test_ci_read_cannot_write_and_publish_can_upload(client):
    h = auth(client)
    assert client.post('/api/tenants', headers=h, json={'slug': 'scope302'}).status_code == 201
    for scope in ('read', 'upload', 'publish'):
        issued = client.post('/api/tenants/scope302/credentials', headers=h,
                             json={'label': scope, 'scope': scope, 'lifetime_minutes': 30})
        assert issued.status_code == 201
        bearer = {'Authorization': 'Bearer ' + issued.json()['token']}
        upload = client.post(f'/api/ci/scope302/artifacts/{scope}.txt', headers=bearer,
                             files={'file': ('sample', b'content')})
        assert upload.status_code == (403 if scope == 'read' else 201), upload.text
        publish = client.post('/api/ci/scope302/publish', headers=bearer,
                              json={'kind': 'apt', 'project': 'example', 'distribution': 'stable', 'artifact_names': []})
        if scope != 'publish':
            assert publish.status_code == 403
    result = client.get('/api/tenants/scope302/artifacts', headers=h)
    assert result.status_code == 200
    assert 'read.txt' not in str(result.json())


def test_unlimited_tenant_quota_remains_null(client):
    h = auth(client)
    tenants = client.get('/api/tenants', headers=h).json()
    assert next(t for t in tenants if t['slug'] == 'default')['quota_bytes'] is None
    created = client.post('/api/tenants', headers=h, json={'slug': 'unlimited302'})
    assert created.status_code == 201
    assert next(t for t in client.get('/api/tenants', headers=h).json()
                if t['slug'] == 'unlimited302')['quota_bytes'] is None


def test_oci_uses_admin_limit_after_runtime_change(client):
    h = auth(client)
    assert client.post('/api/tenants', headers=h, json={'slug': 'ocilimit302'}).status_code == 201
    issued = client.post('/api/tenants/ocilimit302/credentials', headers=h,
                         json={'label':'oci302', 'scope':'publish', 'lifetime_minutes':15})
    assert issued.status_code == 201
    bearer = {'Authorization': 'Bearer ' + issued.json()['token']}
    data = b'a' * 768
    digest = hashlib.sha256(data).hexdigest()
    assert client.patch('/api/admin/settings/limits', headers=h,
                        json={'max_upload_bytes': 512}).status_code == 200
    response = client.post(f'/v2/ocilimit302/repo/blobs/uploads/?digest=sha256:{digest}',
                           headers=bearer, content=data)
    assert response.status_code == 413, response.text
    # A resumed upload must apply the same persisted limit.
    session = client.post("/v2/ocilimit302/repo/blobs/uploads/", headers=bearer)
    assert session.status_code == 202
    assert client.patch(session.headers["Location"], headers=bearer, content=data).status_code == 413


def test_compose_mirror_is_service_and_package_contains_opt():
    root = Path(__file__).resolve().parents[1]
    compose = (root / 'docker-compose.yml').read_text()
    assert compose.index('\n  mirror:') < compose.index('\nvolumes:')
    assert '"dist/" usr opt' in (root / 'packaging/build.sh').read_text()
