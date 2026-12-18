"""Export and offline verification of non-fiscal administrative receipt ledgers."""

import argparse
import json
from . import receipt_bundle
from .audit_cli import _read_key


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    out = sub.add_parser("export")
    out.add_argument("destination")
    out.add_argument("--tenant", required=True, type=int)
    out.add_argument("--page-size", type=int, default=100)
    out.add_argument("--hmac-key-file")
    check = sub.add_parser("verify")
    check.add_argument("directory")
    check.add_argument("--hmac-key-file")
    check.add_argument("--require-authentication", action="store_true")
    args = parser.parse_args(argv)
    try:
        key = _read_key(args.hmac_key_file)
        if args.operation == "verify":
            result = receipt_bundle.verify(args.directory, key=key, require_authentication=args.require_authentication)
        else:
            from .config import Settings
            from .db import make_engine, session_factory

            engine = make_engine(Settings())
            try:
                with session_factory(engine)() as db:
                    result = receipt_bundle.export(
                        db, args.destination, tenant_id=args.tenant, page_size=args.page_size, key=key
                    )
            finally:
                engine.dispose()
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"receipt bundle failed: {exc}\n")


if __name__ == "__main__":
    main()
