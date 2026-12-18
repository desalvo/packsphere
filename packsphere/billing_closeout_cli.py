"""Export non-fiscal closeouts from one PostgreSQL read snapshot; verify files offline."""

from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import stat
from sqlalchemy import text
from .billing_closeout import closeout, verify_closeout, authenticate_closeout
from .config import Settings
from .db import make_engine, session_factory

MAX_CLOSEOUT_BYTES = 32 * 1024 * 1024


def read_hmac_key(path):
    """Only use a private, regular key file; never follow links."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_mode & 0o077
            or info.st_size < 32
            or info.st_size > 4096
        ):
            raise ValueError("Unsafe HMAC key file")
        key = os.read(fd, 4097)
        after = os.fstat(fd)
        if len(key) != info.st_size or (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise ValueError("HMAC key file changed")
        return key
    finally:
        os.close(fd)


def verify_file(path, *, hmac_key=None, require_authentication=False):
    source = Path(path)
    fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_CLOSEOUT_BYTES:
            raise ValueError("Unsafe or oversized closeout file")
        with os.fdopen(fd, "rb", closefd=False) as reader:
            data = reader.read(MAX_CLOSEOUT_BYTES + 1)
        after = os.fstat(fd)
        if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_nlink) != (
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
            info.st_nlink,
        ) or len(data) != info.st_size:
            raise ValueError("Closeout file changed while reading")
        if len(data) > MAX_CLOSEOUT_BYTES:
            raise ValueError("Oversized closeout file")
        payload = json.loads(data)
        verify_closeout(payload, hmac_key=hmac_key, require_authentication=require_authentication)
        return {
            "verified": True,
            "tenant_id": payload["tenant_id"],
            "count": payload["count"],
            "sha256": payload["sha256"],
        }
    finally:
        os.close(fd)


def export_closeout(db, tenant_id, output, *, engine_dialect="postgresql", hmac_key=None):
    """Caller owns an unstarted session. Do not permit an unlocked read snapshot."""
    if engine_dialect != "postgresql":
        raise ValueError("Repeatable-read PostgreSQL required for consistent export")
    target = Path(output).absolute()
    if target.exists() or target.is_symlink() or not target.parent.is_dir() or target.parent.is_symlink():
        raise ValueError("Output must be new, in an existing non-symlink directory")
    # Must run before first SELECT inside this transaction.
    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
    report = closeout(db, tenant_id)
    verify_closeout(report)
    if hmac_key is not None:
        report = authenticate_closeout(report, hmac_key)
    data = (json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()
    if len(data) > MAX_CLOSEOUT_BYTES:
        raise ValueError("Closeout exceeds export capacity")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as writer:
            writer.write(data)
            writer.flush()
            os.fsync(writer.fileno())
        return {"output": str(target), "tenant_id": tenant_id, "count": report["count"], "sha256": report["sha256"]}
    except Exception:
        target.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description="Non-fiscal PackSphere billing closeout")
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("export")
    generate.add_argument("tenant_id", type=int)
    generate.add_argument("output")
    verify = sub.add_parser("verify")
    verify.add_argument("input")
    for cmd in (generate, verify):
        cmd.add_argument("--hmac-key-file")
    verify.add_argument("--require-authentication", action="store_true")
    args = parser.parse_args(argv)
    key = read_hmac_key(args.hmac_key_file) if args.hmac_key_file else None
    if args.command == "verify":
        result = verify_file(args.input, hmac_key=key, require_authentication=args.require_authentication)
    else:
        engine = make_engine(Settings())
        try:
            factory = session_factory(engine)
            with factory() as db:
                with db.begin():
                    result = export_closeout(
                        db, args.tenant_id, args.output, engine_dialect=engine.dialect.name, hmac_key=key
                    )
        finally:
            engine.dispose()
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
