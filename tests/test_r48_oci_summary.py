"""OCI metadata-only inventory and authorization boundaries."""
import hashlib
from test_core import auth, client  # noqa: F401


def test_summary_inventory_and_authorization(client):
    headers = auth(client)
    assert client.post('/api/tenants', headers=headers, json={'slug': 'overview'}).status_code in (200, 201)
    result = client.post('/api/tenants/overview/credentials', headers=headers,
        json={'label': 'publisher', 'scope': 'publish', 'lifetime_minutes': 15})
    credential = {'Authorization': 'Bearer ' + result.json()['token']}
    endpoint = '/api/oci/overview/demo/integrity/summary'
    assert client.get(endpoint).status_code == 401
    empty = client.get(endpoint, headers=credential)
    assert empty.status_code == 200, empty.text
    assert empty.json()['counts']['blobs'] == 0
    assert empty.json()['checksum_verified'] is False
    payload = b'r48 blob'
    digest = 'sha256:' + hashlib.sha256(payload).hexdigest()
    created = client.post('/v2/overview/demo/blobs/uploads/?digest=' + digest,
                          headers=credential, content=payload)
    assert created.status_code == 201, created.text
    overview = client.get(endpoint, headers=credential)
    assert overview.status_code == 200, overview.text
    assert overview.json()['counts']['blobs'] == 1
    assert overview.json()['bytes']['blobs'] == len(payload)
    assert overview.json()['checksum_verified'] is False
