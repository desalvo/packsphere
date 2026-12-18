"""Verify portable administrative receipt ledger pages offline (not proof of payment)."""

import argparse
import json
from pathlib import Path
from .billing_receipt_ledger import verify_pages
import os
import stat


def _read_json(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 8 * 1024 * 1024:
            raise ValueError("Unsafe ledger page file")
        data = os.read(fd, 8 * 1024 * 1024 + 1)
        after = os.fstat(fd)
        if (
            len(data) != before.st_size
            or len(data) > 8 * 1024 * 1024
            or (before.st_ino, before.st_dev, before.st_mtime_ns) != (after.st_ino, after.st_dev, after.st_mtime_ns)
        ):
            raise ValueError("Ledger page modified while reading")

        def unique(pairs):
            result = {}
            for k, v in pairs:
                if k in result:
                    raise ValueError("Duplicate JSON key")
                result[k] = v
            return result

        return json.loads(
            data, object_pairs_hook=unique, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON"))
        )
    finally:
        os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", nargs="+", help="Ordered page files, beginning at cursor zero")
    args = parser.parse_args(argv)
    try:
        if len(args.pages) > 10000:
            raise ValueError("Too many page files")
        documents = (_read_json(Path(name)) for name in args.pages)
        result = verify_pages(documents)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"verified": False, "error": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
