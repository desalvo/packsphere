"""Optional SFTP subsystem. Only read-only mounts are exposed, with no system shell."""

import argparse
import base64
from contextlib import nullcontext
from contextlib import ExitStack
from functools import wraps
import os
from pathlib import Path
import socket
import stat
import threading
import time

from fastapi import HTTPException
import paramiko as ssh
from sqlalchemy import select

from .config import Settings
from .db import Tenant, make_engine, session_factory
from .download_metering import ledger_meter
from .storage import StorageError, make_store
from .webdav import mount_namespace
from .writer_fencing import coordinated_writer_lock, WriterFenceBusy


def parts(path):
    if not isinstance(path, str) or len(path) > 2048 or "\x00" in path or "\\" in path:
        raise ValueError("Invalid path")
    path = [v for v in path.split("/") if v not in {"", "."}]
    if ".." in path:
        raise ValueError("Outside mount")
    return path


def attributes(name, folder, size):
    item = ssh.SFTPAttributes()
    item.filename = name
    item.st_mode = (stat.S_IFDIR | 0o555) if folder else (stat.S_IFREG | 0o444)
    item.st_size = size or 0
    return item


def guarded(method):
    @wraps(method)
    def apply(*args, **kwargs):
        try:
            from .registry_store import worker_checkout

            if isinstance(args[0], Files):
                with worker_checkout(getattr(args[0].session, "registry_settings", None)):
                    return method(*args, **kwargs)
            return method(*args, **kwargs)
        except HTTPException as error:
            return ssh.SFTP_NO_SUCH_FILE if error.status_code == 404 else ssh.SFTP_PERMISSION_DENIED
        except (ValueError, OSError, StorageError, OverflowError, WriterFenceBusy):
            return ssh.SFTP_FAILURE

    return apply


class Session(ssh.ServerInterface):
    def __init__(self, namespace, factory, store):
        self.authorize, self.listing, self.locate = namespace
        self.factory = factory
        self.store = store
        self.header = None
        self.used = False

    def get_allowed_auths(self, username):
        return "password"

    def check_auth_password(self, username, password):
        if not username or ":" in username or not password.startswith("pssftp_"):
            return ssh.AUTH_FAILED
        header = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
        try:
            self.authorize(header)
        except HTTPException:
            return ssh.AUTH_FAILED
        self.header = header
        return ssh.AUTH_SUCCESSFUL

    def check_channel_request(self, kind, chanid):
        if kind != "session" or self.used or self.header is None:
            return ssh.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
        self.used = True
        return ssh.OPEN_SUCCEEDED


class Reader(ssh.SFTPHandle):
    def __init__(self, stack, stream, session, name, size, tenant_id):
        super().__init__()
        self.stack, self.stream, self.session = stack, stream, session
        self.name, self.size, self.tenant_id = name, size, tenant_id
        self.count = 0

    def validate(self):
        allowed, _ = self.session.authorize(self.session.header)
        if self.name[0] not in allowed:
            raise HTTPException(403, "Access revoked")

    @guarded
    def read(self, offset, length):
        self.validate()
        self.stream.seek(offset)
        chunk = self.stream.read(min(length, 256 * 1024))
        self.count += len(chunk)
        return chunk

    @guarded
    def stat(self):
        self.validate()
        return attributes(self.name[-1], False, self.size)

    def close(self):
        if self.stack is not None:
            stack, self.stack = self.stack, None
            with stack:
                if self.count:
                    ledger_meter(self.session.factory, self.tenant_id, "sftp-download")(self.count)


class Files(ssh.SFTPServerInterface):
    def __init__(self, server, *args, **kwargs):
        super().__init__(server, *args, **kwargs)
        self.session = server
        self.readers = []

    def session_ended(self):
        for reader in self.readers:
            reader.close()

    def scope(self):
        return self.session.authorize(self.session.header)

    @guarded
    def list_folder(self, path):
        rows = self.session.listing(parts(path), *self.scope())
        if rows is None or len(rows) > 1000:
            return ssh.SFTP_FAILURE
        return [attributes(*row) for row in rows]

    @guarded
    def stat(self, path):
        pieces = parts(path)
        scope = self.scope()
        rows = self.session.listing(pieces, *scope)
        if rows is not None:
            return attributes(pieces[-1] if pieces else "/", True, 0)
        return attributes(pieces[-1], False, self.session.locate(pieces, *scope)[3])

    lstat = stat

    @guarded
    def open(self, path, flags, attr):
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND | os.O_EXCL):
            return ssh.SFTP_PERMISSION_DENIED
        self.readers = [r for r in self.readers if r.stack is not None]
        if len(self.readers) >= 16:
            return ssh.SFTP_FAILURE
        name = parts(path)
        kind, ref, digest, size = self.session.locate(name, *self.scope())
        with self.session.factory() as db:
            tenant = db.scalar(select(Tenant.id).where(Tenant.slug == name[0]))
        with ExitStack() as stack:
            resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
            stack.enter_context(
                coordinated_writer_lock(self.session.factory.kw["bind"], resource)
                if resource is not None
                else nullcontext()
            )
            source = stack.enter_context(self.session.store.materialize(ref, digest)) if kind == "artifact" else ref
            fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            stream = stack.enter_context(os.fdopen(fd, "rb"))
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return ssh.SFTP_PERMISSION_DENIED
            reader = Reader(stack.pop_all(), stream, self.session, name, size, tenant)
            self.readers.append(reader)
            return reader


def serve(listener, hostkey, factory, store, root, stop, *, max_sessions=16, max_seconds=3600, registry_settings=None):
    namespace = mount_namespace(factory, Path(root).resolve(), protocol="sftp")
    limit = threading.BoundedSemaphore(max_sessions)

    def run(conn):
        with conn:
            try:
                with ssh.Transport(conn) as transport:
                    transport.add_server_key(hostkey)
                    transport.set_subsystem_handler("sftp", ssh.SFTPServer, Files)
                    session = Session(namespace, factory, store)
                    session.registry_settings = registry_settings
                    transport.start_server(server=session)
                    started = time.monotonic()
                    while transport.is_active() and not stop.wait(0.25):
                        if time.monotonic() - started > (max_seconds if transport.is_authenticated() else 20):
                            break
            except (OSError, EOFError, ssh.SSHException):
                pass
            finally:
                limit.release()

    listener.settimeout(0.25)
    while not stop.is_set():
        try:
            conn, _ = listener.accept()
        except TimeoutError:
            continue
        if not limit.acquire(blocking=False):
            conn.close()
            continue
        threading.Thread(target=run, args=(conn,), daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-key", type=Path, required=True)
    parser.add_argument("--listen", default="127.0.0.1")
    parser.add_argument("--port", default=2222, type=int)
    args = parser.parse_args()
    key = args.host_key
    if key.is_symlink() or not key.is_file() or key.stat().st_mode & 0o077:
        parser.error("Provide a private server host key with mode 0600")
    hostkey = ssh.PKey.from_path(key)
    settings = Settings()
    engine = make_engine(settings)
    try:
        with socket.create_server((args.listen, args.port)) as listener:
            serve(
                listener,
                hostkey,
                session_factory(engine),
                make_store(settings),
                settings.storage_root,
                threading.Event(),
                registry_settings=settings,
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
