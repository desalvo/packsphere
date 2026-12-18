"""Read-only bounded integrity manifest for local database backup archives."""

from __future__ import annotations
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path

MAX_BYTES = 64 * 1024**3


def inspect(path: str | Path, expected: str | None = None) -> dict:
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= MAX_BYTES:
            raise ValueError("Not a bounded nonempty regular backup file")
        digest = hashlib.sha256()
        size = 0
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("Backup size limit exceeded")
            digest.update(chunk)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ) or size != after.st_size:
            raise ValueError("Backup changed during inspection")
        value = digest.hexdigest()
        if expected is not None:
            if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected.lower()):
                raise ValueError("Invalid expected SHA-256")
            if not __import__("hmac").compare_digest(value, expected.lower()):
                raise ValueError("Backup checksum mismatch")
        return {"valid": True, "sha256": value, "size": size}
    finally:
        os.close(fd)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only local database backup integrity check")
    parser.add_argument("archive")
    parser.add_argument("--sha256", help="Expected SHA-256 value")
    parser.add_argument("--catalog", help="Backup inventory JSON with sha256 for each file")
    parser.add_argument(
        "--catalog-key-file", help="Require an authenticated backup catalog using this local HMAC key file"
    )
    args = parser.parse_args(argv)
    try:
        if args.catalog_key_file and not args.catalog:
            raise ValueError("Catalog key requires --catalog")
        expected = args.sha256
        if args.catalog:
            if args.sha256:
                raise ValueError("Choose either SHA-256 or catalog")
            from .backup_catalog_auth import load, verify

            catalog = load(args.catalog)
            if args.catalog_key_file:
                catalog = verify(catalog, args.catalog_key_file)
            if (
                not isinstance(catalog, dict)
                or not isinstance(catalog.get("files"), list)
                or len(catalog["files"]) > 100000
            ):
                raise ValueError("Invalid catalog")
            # Even an authenticated catalog cannot authorize ambiguous or malformed entries.
            from .backup_catalog_auth import validate_entries

            validate_entries(catalog, require_inventory_totals=False)
            matches = [
                row for row in catalog["files"] if isinstance(row, dict) and row.get("name") == Path(args.archive).name
            ]
            if len(matches) != 1 or not isinstance(matches[0].get("sha256"), str):
                raise ValueError("Catalog entry missing or ambiguous")
            expected = matches[0]["sha256"]
            if type(matches[0].get("bytes")) is not int or matches[0]["bytes"] <= 0:
                raise ValueError("Invalid catalog size")
        result = inspect(args.archive, expected)
        if args.catalog and result["size"] != matches[0]["bytes"]:
            raise ValueError("Catalog size mismatch")
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "error": type(exc).__name__}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
