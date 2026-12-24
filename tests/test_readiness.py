import asyncio
from types import SimpleNamespace
from threading import Event
from unittest.mock import MagicMock, Mock

from sqlalchemy import create_engine

from packsphere.readiness import Readiness


def test_separate_probes_and_redaction(client, monkeypatch):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").json() == {"status": "ready"}

    async def unavailable(_self):
        return False

    monkeypatch.setattr(Readiness, "ready", unavailable)
    result = client.get("/readyz")
    assert result.status_code == 503
    assert "no-store" in result.headers["cache-control"]
    assert client.get("/healthz").status_code == 200


def test_uninitialized_schema_and_missing_storage_are_not_ready(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "empty.db"))
    try:
        assert not asyncio.run(Readiness(engine, tmp_path, object()).ready())
        assert not asyncio.run(Readiness(MagicMock(), tmp_path / "absent", object()).ready())
    finally:
        engine.dispose()


def test_stalled_bucket_is_bounded_and_does_not_accumulate_threads(tmp_path):

    stop = Event()
    storage = SimpleNamespace(client=Mock(), bucket="private")
    storage.client.head_bucket.side_effect = lambda **kwargs: stop.wait(10)
    check = Readiness(MagicMock(), tmp_path, storage, timeout=0.15)

    async def run():
        try:
            assert await asyncio.gather(*(check.ready() for _ in range(10))) == [False] * 10
            assert not await check.ready()
            assert storage.client.head_bucket.call_count == 1
        finally:
            stop.set()

    asyncio.run(asyncio.wait_for(run(), timeout=2))
    assert check._done.wait(1)
    assert not asyncio.run(check.ready())
