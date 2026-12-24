"""Authenticate backup catalogs with a separately provisioned HMAC secret."""

from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import os
import stat
from pathlib import Path

MAX_CATALOG = 16 * 1024 * 1024
MAX_SECRET = 4096


def read_regular(path: str | Path, limit: int) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= limit:
            raise ValueError("Invalid regular input file")
        chunks = []
        total = 0
        while True:
            block = os.read(fd, min(1024 * 1024, limit + 1 - total))
            if not block:
                break
            total += len(block)
            if total > limit:
                raise ValueError("Input file too large")
            chunks.append(block)
        after = os.fstat(fd)

        def identity(st):
            return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

        if total != before.st_size or identity(before) != identity(after):
            raise ValueError("Input changed during reading")
        return b"".join(chunks)
    finally:
        os.close(fd)


def canonical(catalog: dict) -> bytes:
    if not isinstance(catalog, dict) or not isinstance(catalog.get("files"), list):
        raise ValueError("Invalid backup catalog")
    if "authentication" in catalog:
        raise ValueError("Catalog payload contains an authentication field")
    return json.dumps(catalog, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode(
        "utf-8"
    )


def _key(key_file: str | Path) -> bytes:
    secret = read_regular(key_file, MAX_SECRET)
    if len(secret) < 32:
        raise ValueError("HMAC key must contain at least 32 bytes")
    return secret


def sign(catalog: dict, key_file: str | Path) -> dict:
    digest = hmac.new(
        _key(key_file), b"packsphere-backup-catalog-v1\0" + canonical(catalog), hashlib.sha256
    ).hexdigest()
    return {
        **catalog,
        "authentication": {"algorithm": "HMAC-SHA256", "domain": "packsphere-backup-catalog-v1", "mac": digest},
    }


def verify(catalog: dict, key_file: str | Path) -> dict:
    if not isinstance(catalog, dict):
        raise ValueError("Invalid catalog")
    auth = catalog.get("authentication")
    if (
        not isinstance(auth, dict)
        or set(auth) != {"algorithm", "domain", "mac"}
        or auth.get("algorithm") != "HMAC-SHA256"
        or auth.get("domain") != "packsphere-backup-catalog-v1"
    ):
        raise ValueError("Missing or invalid catalog authentication")
    mac = auth.get("mac")
    if not isinstance(mac, str) or len(mac) != 64 or any(c not in "0123456789abcdef" for c in mac):
        raise ValueError("Invalid catalog MAC")
    payload = {k: v for k, v in catalog.items() if k != "authentication"}
    expected = sign(payload, key_file)["authentication"]["mac"]
    if not hmac.compare_digest(mac, expected):
        raise ValueError("Catalog authentication failed")
    return payload


def validate_entries(catalog: dict, *, require_inventory_totals: bool = True) -> None:
    """Strictly validate a catalog's archive records before consuming its metadata.

    Standalone integrity catalogs may omit aggregate inventory totals; full
    inventories must contain both totals and use canonical backup names.
    """
    from .backup_integrity import MAX_BYTES
    from .backups import NAME

    if not isinstance(catalog, dict) or not isinstance(catalog.get("files"), list):
        raise ValueError("Invalid backup catalog")
    rows = catalog["files"]
    if len(rows) > 100000:
        raise ValueError("Catalog entry limit exceeded")
    names = set()
    sizes = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"name", "bytes", "sha256"}:
            raise ValueError("Invalid catalog entry schema")
        name, size, digest = row["name"], row["bytes"], row["sha256"]
        if not isinstance(name, str) or not name or "/" in name or "\\" in name or name in {".", ".."}:
            raise ValueError("Invalid catalog archive name")
        if require_inventory_totals and not NAME.fullmatch(name):
            raise ValueError("Invalid inventory archive name")
        if name in names:
            raise ValueError("Duplicate catalog archive name")
        names.add(name)
        if type(size) is not int or not 0 < size <= MAX_BYTES:
            raise ValueError("Invalid catalog archive size")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid catalog archive digest")
        sizes += size
    if require_inventory_totals:
        if (
            set(catalog) != {"count", "total_bytes", "files"}
            or type(catalog["count"]) is not int
            or type(catalog["total_bytes"]) is not int
            or catalog["count"] != len(rows)
            or catalog["total_bytes"] != sizes
        ):
            raise ValueError("Invalid inventory totals")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in catalog")
        result[key] = value
    return result


def load(path: str | Path) -> dict:
    value = json.loads(read_regular(path, MAX_CATALOG), object_pairs_hook=_unique_pairs)
    if not isinstance(value, dict):
        raise ValueError("Invalid catalog")
    return value


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sign or verify offline backup catalogs")
    ap.add_argument("catalog")
    ap.add_argument("--key-file", required=True)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--sign", action="store_true")
    group.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    try:
        catalog = load(args.catalog)
        if args.sign:
            value = sign(catalog, args.key_file)
            print(json.dumps(value, sort_keys=True))
        else:
            verify(catalog, args.key_file)
            print(json.dumps({"valid": True, "authenticated": True}, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "error": type(exc).__name__}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
