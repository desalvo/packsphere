"""Read-only inventory of local PackSphere database backups."""

from __future__ import annotations
import argparse
import json
import hashlib
import os
import stat
from pathlib import Path
from .backups import NAME
from .backup_integrity import MAX_BYTES


def inventory(root: str | Path, max_files: int = 10000, *, hash_files: bool = False) -> dict:
    if not 1 <= max_files <= 100000:
        raise ValueError("Invalid inventory limit")
    root = Path(root)
    # Keep one pinned directory descriptor for the entire inventory. Never follow
    # an archive symlink or silently switch roots during a backup verification.
    directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    files = []
    seen_inodes = set()
    try:
        initial = os.fstat(directory_fd)
        if not stat.S_ISDIR(initial.st_mode):
            raise ValueError("Unsafe backup directory")
        entries = sorted(os.listdir(directory_fd))
        for name in entries:
            if not NAME.fullmatch(name):
                continue
            if len(files) >= max_files:
                raise ValueError("Backup inventory limit exceeded")
            # Open even in metadata-only mode: the identity being counted must
            # be the same file whose metadata was inspected.
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
            except OSError as exc:
                raise ValueError("Unsafe backup entry") from exc
            try:
                before = os.fstat(fd)
                if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_BYTES:
                    raise ValueError("Unsafe or oversized backup entry")
                if before.st_nlink != 1 or (before.st_dev, before.st_ino) in seen_inodes:
                    raise ValueError("Hardlinked or duplicated backup entry")
                seen_inodes.add((before.st_dev, before.st_ino))
                record = {"name": name, "bytes": before.st_size}
                if hash_files:
                    sha = hashlib.sha256()
                    count = 0
                    while True:
                        block = os.read(fd, 1024 * 1024)
                        if not block:
                            break
                        count += len(block)
                        if count > MAX_BYTES:
                            raise ValueError("Backup exceeds integrity limit")
                        sha.update(block)
                    record["sha256"] = sha.hexdigest()
                    if count != before.st_size:
                        raise ValueError("Backup changed while hashing")
                after = os.fstat(fd)

                def identity(st):
                    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

                if identity(before) != identity(after):
                    raise ValueError("Backup changed during inventory")
                files.append(record)
            finally:
                os.close(fd)
        final = os.fstat(directory_fd)
        # Detect additions, removals, renames and root replacement during walk.
        if (initial.st_dev, initial.st_ino, initial.st_mtime_ns, initial.st_ctime_ns) != (
            final.st_dev,
            final.st_ino,
            final.st_mtime_ns,
            final.st_ctime_ns,
        ):
            raise ValueError("Backup directory changed during inventory")
        named = os.stat(root, follow_symlinks=False)
        if (named.st_dev, named.st_ino) != (initial.st_dev, initial.st_ino):
            raise ValueError("Backup directory replaced during inventory")
    finally:
        os.close(directory_fd)
    return {"count": len(files), "total_bytes": sum(x["bytes"] for x in files), "files": files}


def verify_inventory(root: str | Path, catalog: dict, *, key_file: str | Path) -> dict:
    """Compare every backup with an authenticated catalog; reject missing/extra files."""
    from .backup_catalog_auth import verify

    payload = verify(catalog, key_file)
    from .backup_catalog_auth import validate_entries

    validate_entries(payload)
    old = payload["files"]
    actual = inventory(root, max_files=max(1, len(old)), hash_files=True)
    # Compare exact metadata, not only the digest of files that happen to exist.
    if sorted(actual["files"], key=lambda x: x["name"]) != sorted(old, key=lambda x: x["name"]):
        raise ValueError("Backup inventory differs from authenticated catalog")
    if payload.get("count") != actual["count"] or payload.get("total_bytes") != actual["total_bytes"]:
        raise ValueError("Catalog totals differ")
    return {"valid": True, "authenticated": True, "count": actual["count"], "total_bytes": actual["total_bytes"]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only local backup inventory")
    parser.add_argument("--root", required=True)
    parser.add_argument("--max-files", type=int, default=10000)
    parser.add_argument("--hash-files", action="store_true", help="Hash each backup for an attestable catalog")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sign-key-file", help="Create authenticated inventory with this HMAC key")
    group.add_argument("--verify-catalog", help="Verify every local backup against an authenticated JSON catalog")
    parser.add_argument("--catalog-key-file", help="HMAC key for --verify-catalog")
    args = parser.parse_args(argv)
    try:
        if args.verify_catalog:
            if not args.catalog_key_file:
                raise ValueError("--verify-catalog requires --catalog-key-file")
            from .backup_catalog_auth import load

            result = verify_inventory(args.root, load(args.verify_catalog), key_file=args.catalog_key_file)
        else:
            if args.catalog_key_file:
                raise ValueError("--catalog-key-file requires --verify-catalog")
            result = inventory(args.root, args.max_files, hash_files=args.hash_files or bool(args.sign_key_file))
            if args.sign_key_file:
                from .backup_catalog_auth import sign

                result = sign(result, args.sign_key_file)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": type(exc).__name__}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
