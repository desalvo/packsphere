"""Hold the capture barrier through request handling and the final metering transaction."""

import anyio
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from .writer_fencing import WriterFenceBusy, coordinated_writer_lock


def needs_barrier(scope):
    if scope["type"] != "http":
        return False
    if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
        return True
    if scope["method"] != "GET":
        return False
    path = scope["path"]
    return path.startswith(("/files/", "/repositories/", "/snapshots/", "/v2/", "/dav/", "/api/"))


class CaptureBarrier:
    def __init__(self, app, engine, resource):
        self.app, self.engine, self.resource = app, engine, resource
        # The default engine has 15 checkouts with overflow. Reserve capacity
        # for the nested business, publication and audit transactions.
        self.capacity = anyio.CapacityLimiter(3)

    async def __call__(self, scope, receive, send):
        if not needs_barrier(scope):
            return await self.app(scope, receive, send)
        async with self.capacity:
            lock = coordinated_writer_lock(self.engine, self.resource)
            try:
                verify = await run_in_threadpool(lock.__enter__)
            except WriterFenceBusy:
                return await JSONResponse({"detail": "Recovery capture active"}, status_code=503)(scope, receive, send)
            try:
                await self.app(scope, receive, send)
                await run_in_threadpool(verify)
            finally:
                with anyio.CancelScope(shield=True):
                    await run_in_threadpool(lock.__exit__, None, None, None)
