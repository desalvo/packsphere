"""Inject faults beyond the buffering audit middleware, at the server's ASGI send."""

import asyncio

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from packsphere.db import Base, LedgerEvent, OutboxEvent
from packsphere.download_metering import DownloadMetering, byte_interval, download_response, ledger_meter
from fastapi import FastAPI, Request


@pytest.mark.parametrize("fail_at,accepted", [(0, 0), (1, 1048576), (2, 2097152), (None, 2097161)])
def test_failed_send_does_not_bill_prefetched_chunks(tmp_path, fail_at, accepted):
    engine = create_engine(f"sqlite:///{tmp_path / 'events.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    path = tmp_path / "large"
    path.write_bytes(b"X" * 2097161)
    app = FastAPI()

    @app.middleware("http")
    async def buffered(request, call_next):
        return await call_next(request)

    @app.get("/")
    def get(request: Request):
        return download_response(request, path, path.stat().st_size, ledger_meter(factory, 1, "artifact-download"))

    app.add_middleware(DownloadMetering)

    async def request():
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "query_string": b"",
            "asgi": {"spec_version": "2.4"},
            "http_version": "1.1",
            "scheme": "http",
        }
        chunks = []

        async def send(message):
            if message["type"] == "http.response.body" and message.get("body"):
                if len(chunks) == fail_at:
                    raise BrokenPipeError("simulated failed send")
                chunks.append(len(message["body"]))

        async def receive():
            await asyncio.Event().wait()

        try:
            await app(scope, receive, send)
        except (BrokenPipeError, ExceptionGroup) as exc:
            assert fail_at is not None
            if isinstance(exc, ExceptionGroup):
                assert exc.subgroup(BrokenPipeError)
        assert sum(chunks) == accepted

    asyncio.run(request())
    with factory() as db:
        events = db.scalars(select(LedgerEvent)).all()
        assert [row.quantity for row in events] == ([accepted] if accepted else [])
        assert [row.event_key for row in db.scalars(select(OutboxEvent))] == [
            "ledger:" + row.event_key for row in events
        ]
    engine.dispose()


@pytest.mark.parametrize("header", ["bytes=" + "9" * 6000 + "-", "bytes=-0", "bytes=-", "bytes=0-1,2-3", ""])
def test_invalid_or_unbounded_range_is_not_a_full_download(header):
    assert byte_interval(header, 9) is None
