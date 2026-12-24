"""S3 data plane for OCI and package repositories. The SQL catalog is the commit point.

Registry protocol handlers operate on a private, rebuildable POSIX checkout.
Each successful publication is recoverable from the database and bucket alone.
No reliance on endpoint-specific conditional PUT or cross-key atomicity.
"""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import uuid

import anyio
from sqlalchemy import Column, Integer, MetaData, String, Table, Text, select, update
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from .storage import HASH, PosixStore, S3Store, StorageError

catalog = Table(
    "registry_catalog",
    MetaData(),
    Column("id", Integer, primary_key=True),
    Column("bucket", String(255), nullable=False),
    Column("generation", String(32), nullable=False),
    Column("pending", String(32)),
    Column("entries", Text, nullable=False),
)
TREES = ("oci", "repositories")


def key(name, digest):
    parts = PurePosixPath(name).parts
    if (
        len(parts) < 3
        or parts[0] not in TREES
        or not re.fullmatch("[1-9][0-9]*", parts[1])
        or ".." in parts
        or "/".join(parts) != name
        or not HASH.fullmatch(digest)
    ):
        raise StorageError("Invalid registry catalog entry")
    return f"registry/v1/{parts[0]}/{parts[1]}/sha256/{digest}"


def scan(root):
    entries = {}
    for tree in TREES:
        folder = root / tree
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise StorageError("Unsafe registry directory")
        if not folder.exists():
            continue

        def failed(error):
            raise error

        for parent, directories, files in os.walk(folder, onerror=failed):
            if any((Path(parent) / d).is_symlink() for d in directories):
                raise StorageError("Unsafe registry subdirectory")
            for filename in files:
                path = Path(parent) / filename
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise StorageError("Unsafe registry file")
                if filename in {".quota.lock", ".publish.lock"} or (
                    path.parent.name == "uploads" and re.fullmatch(r"[a-f0-9-]+\.lock", filename)
                ):
                    continue
                name = path.relative_to(root).as_posix()
                digest = PosixStore._digest(path)
                key(name, digest)
                entries[name] = [digest, info.st_size, info.st_mtime_ns]
    return entries


def encode(entries):
    return json.dumps(entries, sort_keys=True, separators=(",", ":"))


class Registry:
    def __init__(self, engine, root, store):
        if not isinstance(store, S3Store):
            raise StorageError("The S3 registry requires S3 artifact storage")
        self.engine, self.root, self.store = engine, Path(root).resolve(), store
        self.marker = self.root / ".registry-checkout"
        self.intent = self.root / ".registry-intent"

    @contextmanager
    def lock(self):
        self.root.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.root / ".registry-lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)

    def state(self):
        with self.engine.connect() as conn:
            row = conn.execute(select(catalog).where(catalog.c.id == 1)).one()
        if row.bucket != self.store.bucket:
            raise StorageError("Registry bucket differs from catalog")
        return row

    def initialize(self):
        # Explicit, offline, one-time import. Never implicitly adopt unrelated local files.
        with self.lock():
            catalog.create(self.engine, checkfirst=True)
            with self.engine.begin() as conn:
                if conn.scalar(select(catalog.c.id)):
                    raise StorageError("Registry already initialized")
                entries = scan(self.root)
                self.upload(entries, {})
                gen = uuid.uuid4().hex
                conn.execute(
                    catalog.insert().values(id=1, bucket=self.store.bucket, generation=gen, entries=encode(entries))
                )
            self.record(self.marker, gen)

    def record(self, path, value):
        fd, temp = tempfile.mkstemp(dir=self.root)
        try:
            with os.fdopen(fd, "w") as out:
                out.write(value)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp, path)
            d = os.open(self.root, os.O_DIRECTORY | os.O_RDONLY)
            try:
                os.fsync(d)
            finally:
                os.close(d)
        finally:
            Path(temp).unlink(missing_ok=True)

    def upload(self, entries, before):
        done = set()
        for name, (digest, size, _) in entries.items():
            remote = key(name, digest)
            if remote in done or before.get(name, [])[:2] == [digest, size]:
                continue
            args = {"Metadata": {"sha256": digest}}
            if self.store.encryption != "none":
                args["ServerSideEncryption"] = self.store.encryption
            with (self.root / name).open("rb") as stream:
                self.store.client.upload_fileobj(stream, self.store.bucket, remote, ExtraArgs=args)
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                self.fetch(name, entries[name], Path(tmp) / "verify")
            done.add(remote)

    def fetch(self, name, entry, target):
        digest, size, mtime = entry
        remote = key(name, digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            self.store.client.download_fileobj(self.store.bucket, remote, stream)
        if target.stat().st_size != size or PosixStore._digest(target) != digest:
            raise StorageError("Registry content verification failed")
        os.utime(target, ns=(mtime, mtime))

    def checkout(self, row, force=False):
        self.root.mkdir(parents=True, exist_ok=True)
        if row.pending:
            raise StorageError("Registry transaction in progress or awaiting recovery")
        entries = json.loads(row.entries)
        if not self.marker.exists() and any((self.root / t).exists() for t in TREES):
            raise StorageError("Use an empty registry checkout")
        if (
            not force
            and self.marker.is_file()
            and self.marker.read_text() == row.generation
            and scan(self.root) == entries
        ):
            return
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            stage = Path(tmp)
            for name, entry in entries.items():
                key(name, entry[0])
                self.fetch(name, entry, stage / name)
            # Never serve partial restores. The marker is advanced only after both trees.
            self.record(self.marker, "restoring")
            for tree in TREES:
                target = self.root / tree
                if target.is_symlink():
                    raise StorageError("Unsafe checkout")
                if target.exists():
                    os.rename(target, stage / ("old-" + tree))
                if (stage / tree).exists():
                    os.rename(stage / tree, target)
            self.record(self.marker, row.generation)

    def begin(self, write):
        row = self.state()
        self.checkout(row)
        if not write:
            return
        token = uuid.uuid4().hex
        self.record(self.intent, encode([token, json.loads(row.entries)]))
        with self.engine.begin() as conn:
            changed = conn.execute(
                update(catalog)
                .where(catalog.c.id == 1, catalog.c.pending.is_(None), catalog.c.generation == row.generation)
                .values(pending=token)
            )
            if changed.rowcount != 1:
                raise StorageError("Registry writer lost ownership")
        return token

    def finish(self, token):
        entries = scan(self.root)
        self.record(self.intent, encode([token, entries]))
        self.publish(token, entries)

    def publish(self, token, entries):
        row = self.state()
        if not token or token != row.pending or entries != scan(self.root):
            raise StorageError("Invalid pending checkout")
        old = json.loads(row.entries)
        self.upload(entries, old)
        gen = token if entries != old else row.generation
        with self.engine.begin() as conn:
            result = conn.execute(
                update(catalog)
                .where(catalog.c.id == 1, catalog.c.pending == token, catalog.c.generation == row.generation)
                .values(pending=None, generation=gen, entries=encode(entries))
            )
            if result.rowcount != 1:
                raise StorageError("Stale registry writer")
        self.record(self.marker, gen)
        self.intent.unlink(missing_ok=True)

    def recover(self):
        token, entries = json.loads(self.intent.read_text())
        self.publish(token, entries)


@contextmanager
def worker_checkout(settings, *, write=False, verify=None):
    """Cover both checkout and publication with the configured capture barrier."""
    backend = getattr(settings, "registry_backend", "posix")
    if backend == "posix":
        yield
        return
    if backend != "s3":
        raise StorageError("Unknown registry backend")
    from .db import make_engine
    from .storage import make_store
    from .writer_fencing import configured_writer

    engine = make_engine(settings)
    try:
        reg = Registry(engine, settings.storage_root, make_store(settings))
        with configured_writer(settings=settings, dry_run=not write) as verify_lock, reg.lock():
            token = reg.begin(write)
            try:
                yield
            except BaseException:
                if token and scan(reg.root) == json.loads(reg.state().entries):
                    reg.recover()
                raise
            if token:
                verify_lock()
                if verify is not None:
                    verify()
                reg.finish(token)
    finally:
        engine.dispose()


class RegistryMiddleware:
    def __init__(self, app, registry):
        self.app, self.registry = app, registry
        self.capacity = anyio.CapacityLimiter(1)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith(
            ("/api/", "/repositories/", "/snapshots/", "/v2/", "/dav/", "/readyz")
        ):
            return await self.app(scope, receive, send)
        async with self.capacity:
            lock = self.registry.lock()

            async def unavailable():
                await JSONResponse({"detail": "Registry storage unavailable"}, status_code=503)(scope, receive, send)

            try:
                await run_in_threadpool(lock.__enter__)
            except Exception:
                return await unavailable()
            try:
                try:
                    token = await run_in_threadpool(
                        self.registry.begin, scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}
                    )
                except Exception:
                    return await unavailable()
                failed = False
                sent = False

                async def commit(message):
                    nonlocal failed, sent
                    if message["type"] == "http.response.start" and token:
                        try:
                            await run_in_threadpool(self.registry.finish, token)
                        except Exception:
                            failed = True
                            await unavailable()
                    if not failed:
                        sent = True
                        await send(message)

                try:
                    await self.app(scope, receive, commit)
                except BaseException:
                    # Only an unchanged pre-dispatch intent is automatically recoverable.
                    if token and not failed and not sent:
                        with anyio.CancelScope(shield=True):
                            try:
                                await run_in_threadpool(self.registry.recover)
                            except Exception:
                                import logging

                                logging.getLogger(__name__).warning("Registry checkout requires offline verification")
                    raise
            finally:
                with anyio.CancelScope(shield=True):
                    await run_in_threadpool(lock.__exit__, None, None, None)


def main():
    from .config import Settings
    from .db import make_engine
    from .storage import make_store

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("initialize", "restore", "recover", "status"))
    args = parser.parse_args()
    settings = Settings()
    reg = Registry(make_engine(settings), settings.storage_root, make_store(settings))
    if args.action == "initialize":
        reg.initialize()
    else:
        with reg.lock():
            if args.action == "recover":
                reg.recover()
            elif args.action == "restore":
                reg.checkout(reg.state(), force=True)
    state = reg.state()
    print(
        json.dumps(dict(generation=state.generation, pending=bool(state.pending), files=len(json.loads(state.entries))))
    )
