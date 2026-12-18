"""Read-only full-fleet audit for local POSIX mirror snapshots."""

from __future__ import annotations
import argparse
import json
from pathlib import Path
import stat
from .mirror import MirrorError, safe_name
from .mirror_reconcile import inspect_mirror


def audit_all(root: str | Path, *, max_mirrors: int = 10000) -> dict:
    if not 1 <= max_mirrors <= 100000:
        raise ValueError("Invalid mirror scan limit")
    base = Path(root)
    try:
        root_stat = base.lstat()
    except FileNotFoundError as exc:
        raise MirrorError("Mirror root does not exist") from exc
    if not stat.S_ISDIR(root_stat.st_mode):
        raise MirrorError("Mirror root must be a real directory")
    inspected = []
    entries = sorted((e for e in base.iterdir() if not e.name.startswith(".")), key=lambda p: p.name)
    if len(entries) > max_mirrors:
        raise MirrorError("Mirror scan limit exceeded")
    for entry in entries:
        # Hidden operational entries must not be interpreted as mirror definitions.
        if entry.name.startswith("."):
            continue
        try:
            if safe_name(entry.name) != entry.name:
                raise MirrorError("Unsafe mirror directory name")
            mode = entry.lstat().st_mode
            if not stat.S_ISDIR(mode):
                raise MirrorError("Mirror entry is not a real directory")
            result = inspect_mirror(base, entry.name)
            status = "ok" if result["state_consistent"] else "reconcile_required"
            inspected.append(
                {
                    "mirror": entry.name,
                    "status": status,
                    "files": result["files"],
                    "bytes": result["bytes"],
                    "snapshot": result["current"],
                }
            )
        except (MirrorError, OSError, ValueError, KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
            inspected.append({"mirror": entry.name, "status": "invalid", "error": type(exc).__name__})
    summary = {
        "total": len(inspected),
        "ok": sum(i["status"] == "ok" for i in inspected),
        "reconcile_required": sum(i["status"] == "reconcile_required" for i in inspected),
        "invalid": sum(i["status"] == "invalid" for i in inspected),
    }
    return {"summary": summary, "mirrors": inspected}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only mirror fleet integrity audit")
    parser.add_argument("--root", required=True)
    parser.add_argument("--max-mirrors", type=int, default=10000)
    parser.add_argument("--output", help="Write JSON report to a new file (never overwrite)")
    parser.add_argument("--json-errors", action="store_true", help="Return machine-readable scan failures")
    args = parser.parse_args(argv)
    try:
        report = audit_all(args.root, max_mirrors=args.max_mirrors)
    except (MirrorError, OSError, ValueError) as exc:
        if not args.json_errors:
            raise
        print(json.dumps({"valid": False, "error": type(exc).__name__}, sort_keys=True))
        return 3
    encoded = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if args.output:
        from os import open as osopen, O_CREAT, O_EXCL, O_WRONLY, O_NOFOLLOW, fdopen

        fd = osopen(args.output, O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0o600)
        with fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(encoded)
            handle.flush()
            import os

            os.fsync(handle.fileno())
    print(encoded, end="")
    return 2 if report["summary"]["invalid"] else (1 if report["summary"]["reconcile_required"] else 0)


if __name__ == "__main__":
    raise SystemExit(main())
