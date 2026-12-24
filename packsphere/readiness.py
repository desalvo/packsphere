"""One bounded dependency probe per process, shared by simultaneous requests."""

import asyncio
import os
import shutil
import threading
import time
from pathlib import Path

from sqlalchemy import select

from .db import GlobalJob, Tenant


class Readiness:
    def __init__(self, engine, root, storage, *, timeout=2.0, cache_seconds=1.0):
        self.engine = engine
        self.root = Path(root)
        self.storage = storage
        self.timeout = timeout
        self.cache_seconds = cache_seconds
        self._lock = threading.Lock()
        self._done = threading.Event()
        self._started = None
        self._completed = None
        self._success = False

    def _probe(self):
        # Never include credentials, storage paths or connection errors in the response.
        success = False
        try:
            with self.engine.connect() as connection:
                connection.execute(select(Tenant.id, Tenant.quota_bytes).limit(1))
                connection.execute(select(GlobalJob.lease_token).limit(1))
            if not self.root.is_dir() or not os.access(self.root, os.R_OK | os.W_OK | os.X_OK):
                return
            if shutil.disk_usage(self.root).free == 0:
                return
            if hasattr(self.storage, "bucket"):
                self.storage.client.head_bucket(Bucket=self.storage.bucket)
            success = True
        except Exception:
            success = False
        finally:
            with self._lock:
                self._completed = time.monotonic()
                self._success = success and self._completed - self._started <= self.timeout
                self._done.set()

    async def ready(self):
        with self._lock:
            now = time.monotonic()
            if self._completed is not None and now - self._completed < self.cache_seconds:
                return self._success
            if self._started is None or self._done.is_set():
                self._done = threading.Event()
                self._started = now
                self._completed = None
                threading.Thread(target=self._probe, name="packsphere-ready", daemon=True).start()
            done = self._done
            deadline = self._started + self.timeout
        # A wedged network mount must neither block liveness nor spawn unbounded threads.
        while not done.is_set():
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            await asyncio.sleep(min(0.01, left))
        with self._lock:
            return self._done is done and self._success
