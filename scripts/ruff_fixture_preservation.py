#!/usr/bin/env python3
"""Temporarily mask imported pytest fixtures for disposable Ruff F401 cleanup.

Never run the prepare step as a release/deployment operation; restore imports
before testing or creating a patch. An interrupted preview must be discarded.
"""
from __future__ import annotations

import argparse
import base64
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "# PACKSPHERE_RUFF_FIXTURE_IMPORT:"
IMPORT = re.compile(r"^from (?:(?:tests\.)?test_[A-Za-z0-9_]+|conftest) import ")
MARKER = re.compile(r"^# PACKSPHERE_RUFF_FIXTURE_IMPORT:([A-Za-z0-9_-]+={0,2})$")


def transform(source: str, *, restore: bool) -> str:
    lines = []
    for line in source.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        ending = line[len(stripped):]
        if restore:
            match = MARKER.fullmatch(stripped)
            if match:
                decoded = base64.urlsafe_b64decode(match.group(1).encode("ascii"))
                lines.append(decoded.decode("utf-8") + ending)
                continue
        elif IMPORT.match(stripped):
            encoded = base64.urlsafe_b64encode(stripped.encode("utf-8")).decode("ascii")
            lines.append(PREFIX + encoded + ending)
            continue
        lines.append(line)
    return "".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "restore"))
    args = parser.parse_args(argv)
    changed = 0
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        before = path.read_text(encoding="utf-8")
        after = transform(before, restore=args.action == "restore")
        if after != before:
            path.write_text(after, encoding="utf-8")
            changed += 1
    print(f"Fixture-safe Ruff {args.action}: {changed} files affected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
