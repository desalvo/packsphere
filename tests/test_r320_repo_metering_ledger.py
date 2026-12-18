"""B10 repository streaming and accounting; ledger boundary regressions."""
from sqlalchemy import select
from packsphere.db import LedgerEvent, Tenant, make_engine
from packsphere.config import Settings
from sqlalchemy.orm import Session
from test_core import client, auth  # noqa: F401


def test_repository_ranges_metering_and_head(client, tmp_path, monkeypatch):
    import packsphere.app as app_module
    headers = auth(client)
    assert client.post('/api/tenants', headers=headers, json={'slug': 'r320repo'}).status_code == 201
    blob = tmp_path / 'repo.bin'
    blob.write_bytes(b'abcdefghij')
    monkeypatch.setattr(app_module, 'resolve', lambda *args: blob)
    monkeypatch.setattr(app_module, 'resolve_generation', lambda *args: blob)
    url = '/repositories/r320repo/demo/apt/stable/noble/index.bin'
    immutable = '/snapshots/r320repo/demo/apt/stable/noble/' + 'a' * 32 + '/index.bin'
    for u in (url, immutable):
        assert client.head(u).status_code == 200
        assert client.head(u, headers={'Range': 'bytes=2-3'}).status_code == 206
        part = client.get(u, headers={'Range': 'bytes=2-5'})
        assert part.status_code == 206 and part.content == b'cdef'
        assert part.headers['content-range'] == 'bytes 2-5/10'
        assert client.get(u, headers={'Range': 'bytes=-2'}).content == b'ij'
        assert client.get(u, headers={'Range': 'bytes=5-2'}).status_code == 416
        assert client.get(u, headers={'Range': 'bytes=0-2,4-5'}).status_code == 416
    engine = make_engine(Settings(database_url=f"sqlite:///{tmp_path/'test.db'}"))
    with Session(engine) as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == 'r320repo'))
        usage = db.scalars(select(LedgerEvent).where(LedgerEvent.tenant_id == tenant.id,
                                                     LedgerEvent.kind == 'download_bytes')).all()
        assert sorted(row.quantity for row in usage) == [2, 2, 4, 4]


def test_manual_ledger_rejects_oversized_key_and_wrong_unit(client):
    h = auth(client)
    assert client.post('/api/tenants', headers=h, json={'slug': 'r320ledger'}).status_code == 201
    url = '/api/tenants/r320ledger/ledger'
    base = {'event_key': 'x' * 144, 'kind': 'download_bytes', 'quantity': 3, 'unit': 'bytes'}
    assert client.post(url, headers=h, json=base).status_code == 422
    assert client.post(url, headers=h, json={**base, 'event_key': 'valid', 'unit': 'jobs'}).status_code == 422
    good = {**base, 'event_key': 'x' * 143}
    assert client.post(url, headers=h, json=good).status_code == 201
    assert client.post(url, headers=h, json=good).json()['idempotent'] is True
