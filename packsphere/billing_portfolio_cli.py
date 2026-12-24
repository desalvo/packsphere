"""Export authenticated, portable administrative portfolio evidence; verify offline."""

from __future__ import annotations
import argparse
import json
import os
import stat
from pathlib import Path
from sqlalchemy import text
from .billing_portfolio import portfolio_snapshot, verify_portfolio_evidence, authenticate_portfolio_evidence
from .billing_closeout_cli import read_hmac_key
from .config import Settings
from .db import make_engine, session_factory

MAX_EVIDENCE_BYTES = 64 * 1024 * 1024


def verify_file(path, *, hmac_key=None, require_authentication=False):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= MAX_EVIDENCE_BYTES:
            raise ValueError("Unsafe portfolio evidence file")
        data = os.read(fd, MAX_EVIDENCE_BYTES + 1)
        after = os.fstat(fd)

        def fields(s):
            return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)

        if fields(before) != fields(after) or len(data) != before.st_size:
            raise ValueError("Portfolio evidence file changed during reading")
        return verify_portfolio_evidence(
            json.loads(data), hmac_key=hmac_key, require_authentication=require_authentication
        )
    finally:
        os.close(fd)


def export_file(db, tenant_id, output, *, engine_dialect="postgresql", hmac_key=None, max_records=10000, page_size=100):
    if engine_dialect != "postgresql":
        raise ValueError("PostgreSQL repeatable-read is required for consistent portfolio export")
    target = Path(output).absolute()
    if target.exists() or target.is_symlink() or not target.parent.is_dir() or target.parent.is_symlink():
        raise ValueError("Output must be new in an existing safe directory")
    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
    report = portfolio_snapshot(db, tenant_id, page_size=page_size, max_records=max_records, include_evidence=True)
    verify_portfolio_evidence(report)
    if hmac_key is not None:
        report = authenticate_portfolio_evidence(report, hmac_key)
    data = (json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()
    if len(data) > MAX_EVIDENCE_BYTES:
        raise ValueError("Portfolio evidence exceeds export size limit")
    fd = os.open(target, os.O_WRONLY | os.O_EXCL | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return {"output": str(target), "tenant_id": tenant_id, "count": report["count"], "sha256": report["sha256"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Portable, non-fiscal PackSphere portfolio evidence")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("tenant_id", type=int)
    export.add_argument("output")
    export.add_argument("--max-records", type=int, default=10000)
    export.add_argument("--page-size", type=int, default=100)
    verify = commands.add_parser("verify")
    verify.add_argument("input")
    verify.add_argument("--require-authentication", action="store_true")
    for command in (export, verify):
        command.add_argument("--hmac-key-file")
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
                    result = export_file(
                        db,
                        args.tenant_id,
                        args.output,
                        engine_dialect=engine.dialect.name,
                        hmac_key=key,
                        max_records=args.max_records,
                        page_size=args.page_size,
                    )
        finally:
            engine.dispose()
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
