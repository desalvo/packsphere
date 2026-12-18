"""Bounded per-job mirror diagnostics with no-follow reads and safe retention."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import time
from pathlib import Path
from .mirror import _atomic_json

MAX_REPORT_BYTES = 16384
REPORT_NAME = re.compile(r"[1-9][0-9]*\.json\Z")


def report_dir(root, *, create=True):
    location = Path(root) / "mirrors" / ".job-reports"
    if create:
        location.mkdir(parents=True, exist_ok=True, mode=0o700)
    if location.is_symlink() or (location.exists() and not location.is_dir()):
        raise ValueError("Unsafe report directory")
    return location


def _job_id(job_id):
    if type(job_id) is not int or job_id < 1:
        raise ValueError("Invalid job")
    return job_id


def _read(path):
    """Read a bounded immutable view and reject replacement during the read."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno == __import__("errno").ELOOP:
            raise ValueError("Unsafe diagnostic report") from exc
        raise
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_REPORT_BYTES:
            raise ValueError("Unsafe or oversized diagnostic report")
        raw = handle.read(MAX_REPORT_BYTES + 1)
        after = os.fstat(handle.fileno())
        current = os.stat(path, follow_symlinks=False)
        if (
            len(raw) > MAX_REPORT_BYTES
            or not stat.S_ISREG(current.st_mode)
            or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)
            or (before.st_dev, before.st_ino) != (current.st_dev, current.st_ino)
            or before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns
        ):
            raise ValueError("Diagnostic report changed during read")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("Invalid diagnostic report")
    return parsed


def write_report(root, job_id, details):
    _job_id(job_id)
    allowed = ("status", "event", "files", "bytes_downloaded", "error_type", "updated_at")
    safe = {key: details[key] for key in allowed if key in details}
    for key in ("status", "event", "error_type"):
        if key in safe:
            safe[key] = str(safe[key])[:80]
    if len(json.dumps(safe).encode("utf-8")) > MAX_REPORT_BYTES:
        raise ValueError("Oversized diagnostic report")
    _atomic_json(report_dir(root) / (str(job_id) + ".json"), safe)


def read_report(root, job_id):
    _job_id(job_id)
    path = report_dir(root, create=False) / (str(job_id) + ".json")
    if not path.parent.exists():
        return {}
    return _read(path) or {}


def list_reports(root, *, limit=100):
    if type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid list limit")
    directory = report_dir(root, create=False)
    if not directory.exists():
        return []
    reports = []
    for path in sorted(directory.iterdir(), key=lambda p: p.name):
        if not REPORT_NAME.fullmatch(path.name):
            continue
        data = _read(path)
        if data is None:
            continue
        reports.append({"job_id": int(path.stem), "progress": data})
        if len(reports) >= limit:
            break
    return reports


def prune_reports(root, *, older_than_days=30, now=None, dry_run=False):
    """Delete old regular reports by inode, refusing changed files and symbolic links."""
    if type(older_than_days) is not int or not 1 <= older_than_days <= 3650:
        raise ValueError("Invalid retention")
    if type(dry_run) is not bool:
        raise ValueError("Invalid dry_run")
    threshold = (time.time() if now is None else float(now)) - older_than_days * 86400
    directory = report_dir(root, create=False)
    if not directory.exists():
        return 0
    removed = 0
    for item in directory.iterdir():
        if not REPORT_NAME.fullmatch(item.name):
            continue
        first = item.lstat()
        if not stat.S_ISREG(first.st_mode) or first.st_mtime >= threshold:
            continue
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            fd = os.open(item, flags)
        except FileNotFoundError:
            continue
        with os.fdopen(fd, "rb") as handle:
            current = os.fstat(handle.fileno())
            again = item.lstat()
            if (
                not stat.S_ISREG(current.st_mode)
                or (first.st_dev, first.st_ino) != (current.st_dev, current.st_ino)
                or (first.st_dev, first.st_ino) != (again.st_dev, again.st_ino)
                or current.st_mtime >= threshold
                or again.st_mtime_ns != current.st_mtime_ns
            ):
                continue
            if not dry_run:
                item.unlink()
            removed += 1
    return removed


def download_report(root, job_id):
    report = read_report(root, job_id)
    if not report:
        return None
    allowed = ("status", "event", "files", "bytes_downloaded", "error_type", "updated_at")
    data = {key: report[key] for key in allowed if key in report}
    encoded = (json.dumps({"job_id": job_id, "progress": data}, sort_keys=True) + "\n").encode("utf-8")
    if len(encoded) > MAX_REPORT_BYTES:
        raise ValueError("Oversized diagnostic report")
    return encoded


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mirror job diagnostics (local storage)")
    parser.add_argument("--root", required=True, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("show")
    show.add_argument("job_id", type=int)
    listing = sub.add_parser("list")
    listing.add_argument("--limit", type=int, default=100)
    prune = sub.add_parser("prune")
    prune.add_argument("--older-than-days", type=int, default=30)
    prune.add_argument("--confirm", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            result = {"job_id": args.job_id, "progress": read_report(args.root, args.job_id)}
        elif args.command == "list":
            result = list_reports(args.root, limit=args.limit)
        else:
            count = prune_reports(args.root, older_than_days=args.older_than_days, dry_run=not args.confirm)
            result = {"dry_run": not args.confirm, "reports": count}
    except (ValueError, OSError, TypeError, json.JSONDecodeError) as exc:
        parser.exit(2, f"Diagnostic operation failed: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
