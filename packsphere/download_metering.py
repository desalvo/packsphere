"""Measure accepted ASGI response bytes across all binary download routes.

A successful ASGI send is the server boundary, not a TCP acknowledgement.
In particular, data yielded into Starlette's middleware buffers is not billed.
"""

from __future__ import annotations

from contextlib import nullcontext
import re
import uuid

import anyio
from fastapi.responses import Response, StreamingResponse
from starlette.concurrency import run_in_threadpool

from .usage_metering import record

_METER = "packsphere.download_meter"


def ledger_meter(factory, tenant_id, prefix):
    key = prefix + ":" + uuid.uuid4().hex

    def account(quantity):
        with factory.begin() as db:
            record(db, tenant_id, key, "download_bytes", quantity)

    return account


class DownloadMetering:
    """Install outside buffering middleware. Finalize once, even on a failed send."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "GET" or _METER in scope:
            return await self.app(scope, receive, send)
        scope[_METER] = None
        accepted = 0
        successful = False

        async def measured_send(message):
            nonlocal successful, accepted
            await send(message)
            if message["type"] == "http.response.start":
                successful = message["status"] in (200, 206)
            elif successful and message["type"] == "http.response.body" and scope[_METER] is not None:
                accepted += len(message.get("body", b""))

        try:
            await self.app(scope, receive, measured_send)
        finally:
            account = scope.pop(_METER)
            if account is not None and accepted:
                with anyio.CancelScope(shield=True):
                    await run_in_threadpool(account, accepted)


class _DownloadResponse(StreamingResponse):
    def __init__(self, chunks, account, **kwargs):
        self.account = account
        super().__init__(chunks, **kwargs)

    async def __call__(self, scope, receive, send):
        if _METER not in scope and scope["method"] == "GET":
            # Standalone OCI routers may be mounted outside PackSphere.
            return await DownloadMetering(self)(scope, receive, send)
        if _METER in scope:
            scope[_METER] = self.account
        await super().__call__(scope, receive, send)


def byte_interval(raw, size):
    """Return a half-open single byte interval, or reject invalid/empty ranges."""
    if raw is None:
        return 0, size
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", raw.strip())
    if not match or not any(match.groups()):
        return None
    left, right = match.groups()
    if left:
        start = int(left)
        stop = min(int(right) + 1, size) if right else size
    else:
        start, stop = max(0, size - int(right)), size
    return (start, stop) if start < stop else None


def download_response(request, source, size, account, *, headers=None):
    """Stream a path or lazy materialization context without charging HEAD or errors."""
    headers = {"Accept-Ranges": "bytes", **(headers or {})}
    ranges = request.headers.getlist("range")
    interval = byte_interval(ranges[0] if ranges else None, size) if len(ranges) <= 1 else None
    if interval is None:
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
    start, stop = interval
    headers["Content-Length"] = str(stop - start)
    if ranges:
        headers["Content-Range"] = f"bytes {start}-{stop - 1}/{size}"
    options = dict(status_code=206 if ranges else 200, headers=headers, media_type="application/octet-stream")
    if request.method == "HEAD":
        return Response(**options)

    def chunks():
        with source() if callable(source) else nullcontext(source) as path:
            with path.open("rb") as stream:
                stream.seek(start)
                remaining = stop - start
                while remaining:
                    data = stream.read(min(1024 * 1024, remaining))
                    if not data:
                        raise OSError("Truncated download")
                    remaining -= len(data)
                    yield data

    return _DownloadResponse(chunks(), account, **options)
