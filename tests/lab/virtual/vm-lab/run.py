"""Run only isolated disposable VMs. Results go to stdout, progress to stderr."""

import argparse
from contextlib import ExitStack, closing
import datetime
import json
import os
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
from guest import image
from host import Interconnect, Node, require


def trial(root, mode):
    secret = secrets.token_urlsafe(34)
    with tempfile.TemporaryDirectory(prefix="ps-guest-") as name:
        path = Path(name)
        with (path / "test.raw").open("xb") as f:
            f.truncate(8 * 1024**2)
        image(path / "root.cpio", root / "kernel/root", root / "localpg/pgserver/pginstall", secret)
        try:
            with ExitStack() as stack:
                bus = stack.enter_context(closing(Interconnect()))
                a, b = [
                    stack.enter_context(
                        closing(Node(path, k, bus, secret, shutil.which("qemu-system-x86_64"), root / "kernel/vmlinuz"))
                    )
                    for k in ("A", "B")
                ]
                a.ready()
                b.ready()
                require(a.boot != b.boot, "Duplicate boot identity")
                from experiment import run

                return run(a, b, bus, mode)
        except Exception:
            for log in sorted(path.iterdir()):
                if log.suffix in (".console", ".err"):
                    print(
                        log.name, log.read_text(errors="replace").replace(secret, "[removed]")[-900:], file=sys.stderr
                    )
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", choices=["crash", "fence"], required=True)
    args = parser.parse_args()
    require(os.geteuid() != 0, "Run unprivileged")
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    root = Path(__file__).resolve().parent.parent
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    result = trial(root, args.run)
    result.update(started=now, completed=datetime.datetime.now(datetime.timezone.utc).isoformat())
    result["source_sha"] = os.environ["LAB_SOURCE_SHA"]
    result["run_id"] = os.environ.get("GITHUB_RUN_ID", "local")
    result["run_attempt"] = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
