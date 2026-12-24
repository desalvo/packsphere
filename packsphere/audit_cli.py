"""Offline administrator audit operations; database credentials are supplied via Settings."""

import argparse
import json
import os
import stat
from datetime import datetime
from pathlib import Path
from .config import Settings
from .db import make_engine, session_factory
from . import audit, audit_evidence, audit_bundle
from .writer_fencing import guard_transaction


def _date(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("ISO-8601 datetime required") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise argparse.ArgumentTypeError("timezone offset required")
    return result


def _store_exclusive(path, data):
    target = Path(path)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(target, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    parent = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


def build_parser():
    parser = argparse.ArgumentParser(description="Administrative audit inspection and retention")
    sub = parser.add_subparsers(dest="operation", required=True)
    for name in ("stats", "list", "export"):
        command = sub.add_parser(name)
        command.add_argument("--tenant", type=int)
        command.add_argument("--outcome", choices=("success", "denied", "failure"))
        command.add_argument("--since", type=_date)
        command.add_argument("--until", type=_date)
        if name == "list":
            command.add_argument("--page", type=int, default=1)
            command.add_argument("--page-size", type=int, default=50)
        if name == "export":
            command.add_argument("output")
            command.add_argument("--max-rows", type=int, default=10000)
    evidence = sub.add_parser("evidence")
    evidence.add_argument("output")
    evidence.add_argument("--tenant", type=int)
    evidence.add_argument("--limit", type=int, default=10000)
    evidence.add_argument("--hmac-key-file")
    verify = sub.add_parser("verify-evidence")
    verify.add_argument("input")
    verify.add_argument("--hmac-key-file")
    verify.add_argument("--require-authentication", action="store_true")
    archive = sub.add_parser("archive-evidence")
    archive.add_argument("output")
    archive.add_argument("--tenant", type=int)
    archive.add_argument("--page-size", type=int, default=1000)
    archive.add_argument("--hmac-key-file")
    verify_archive = sub.add_parser("verify-archive")
    verify_archive.add_argument("input")
    verify_archive.add_argument("--hmac-key-file")
    verify_archive.add_argument("--require-authentication", action="store_true")
    bundle = sub.add_parser("export-bundle")
    bundle.add_argument("output")
    bundle.add_argument("--tenant", type=int)
    bundle.add_argument("--page-size", type=int, default=1000)
    bundle.add_argument("--hmac-key-file")
    check_bundle = sub.add_parser("verify-bundle")
    check_bundle.add_argument("input")
    check_bundle.add_argument("--hmac-key-file")
    check_bundle.add_argument("--require-authentication", action="store_true")
    reconcile = sub.add_parser("reconcile-intents")
    reconcile.add_argument("--limit", type=int, default=100)
    reconcile.add_argument("--before", type=_date)
    reconcile.add_argument("--after-id", type=int, default=0)
    reconcile.add_argument("--through-id", type=int)
    purge = sub.add_parser("prune")
    purge.add_argument("--before", type=_date)
    purge.add_argument("--keep-latest", type=int)
    purge.add_argument("--batch-size", type=int, default=500)
    purge.add_argument("--confirm", action="store_true")
    return parser


def _read_key(path):
    if not path:
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077 or info.st_size > 4096:
            raise ValueError("HMAC key must be a private regular file")
        key = os.read(fd, 4097)
        if len(key) < 32 or len(key) > 4096:
            raise ValueError("Invalid HMAC key length")
        return key
    finally:
        os.close(fd)


def run(args, factory):
    if args.operation == "verify-bundle":
        return audit_bundle.verify(
            args.input, key=_read_key(args.hmac_key_file), require_authentication=args.require_authentication
        )
    if args.operation in ("verify-evidence", "verify-archive"):
        fd = os.open(args.input, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Unsafe audit evidence file")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                raw = stream.read(8 * 1024 * 1024 + 1)
        finally:
            os.close(fd)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError("Audit evidence file too large")

        def unique_pairs(items):
            output = {}
            for k, v in items:
                if k in output:
                    raise ValueError("Duplicate evidence JSON field")
                output[k] = v
            return output

        decoded = json.loads(raw, object_pairs_hook=unique_pairs)
        if args.operation == "verify-archive":
            return audit_evidence.verify_pages(
                decoded, key=_read_key(args.hmac_key_file), require_authentication=args.require_authentication
            )
        return audit_evidence.verify(
            decoded, key=_read_key(args.hmac_key_file), require_authentication=args.require_authentication
        )
    with factory() as db:
        if args.operation == "export-bundle":
            return audit_bundle.export(
                db, args.output, tenant_id=args.tenant, page_size=args.page_size, key=_read_key(args.hmac_key_file)
            )
        if args.operation == "archive-evidence":
            pages = []
            after = 0
            ceiling = None
            key = _read_key(args.hmac_key_file)
            while True:
                page = audit_evidence.snapshot_page(
                    db, tenant_id=args.tenant, after_id=after, through_id=ceiling, limit=args.page_size, key=key
                )
                pages.append(page)
                ceiling = page["through_id"]
                after = page["next_cursor"]
                if not page["has_more"]:
                    break
            audit_evidence.verify_pages(pages, key=key)
            data = json.dumps(pages, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            if len(data.encode("utf-8")) > 8 * 1024 * 1024:
                raise ValueError("Audit archive exceeds 8 MiB; use a narrower tenant or export")
            _store_exclusive(args.output, data)
            return {"output": args.output, "pages": len(pages), "count": sum(p["count"] for p in pages)}
        if args.operation == "evidence":
            data = audit_evidence.snapshot(
                db, tenant_id=args.tenant, limit=args.limit, key=_read_key(args.hmac_key_file)
            )
            encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            _store_exclusive(args.output, encoded)
            return {"output": args.output, "count": data["count"], "watermark": data["watermark"]}
        if args.operation == "reconcile-intents":
            return audit.unresolved_intents(
                db, limit=args.limit, before=args.before, after_id=args.after_id, through_id=args.through_id
            )
        if args.operation == "prune":
            guard_transaction(db, dry_run=not args.confirm)
            result = audit.purge(
                db,
                dry_run=not args.confirm,
                before=args.before,
                keep_latest=args.keep_latest,
                batch_size=args.batch_size,
            )
        else:
            if args.tenant is not None and args.tenant < 1:
                raise ValueError("Invalid tenant identifier")
            stmt = audit.query(db, tenant_id=args.tenant, outcome=args.outcome, since=args.since, until=args.until)
            if args.operation == "stats":
                result = audit.summary(db, stmt)
            elif args.operation == "list":
                result = audit.page(db, stmt, page_number=args.page, page_size=args.page_size)
            elif args.operation == "export":
                csv_text = audit.export_csv(db, stmt, max_rows=args.max_rows)
                _store_exclusive(args.output, csv_text)
                result = {"output": str(args.output), "bytes": len(csv_text.encode("utf-8"))}
            else:
                raise ValueError("Unsupported operation")
    return result


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = make_engine(Settings())
    try:
        result = run(args, session_factory(engine))
        print(json.dumps(result, sort_keys=True, default=str))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"audit operation failed: {exc}\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
