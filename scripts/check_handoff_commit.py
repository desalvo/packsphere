#!/usr/bin/env python3
"""Check that changes to application/CI code carry the portable UAHP checkpoint.

Read newline-delimited paths from stdin (git diff HEAD^ HEAD --name-only).
"""
from __future__ import annotations

import sys

CODE_PREFIXES = ("packsphere/", "scripts/", "tests/", "packaging/", "deploy/", ".github/workflows/")
CODE_FILES = {"pyproject.toml", "VERSION", "REVISION", "Dockerfile", "docker-compose.yml"}
REQUIRED = {"HANDOFF.md", ".handoff/state.json", ".handoff/history.jsonl"}


def validate(changed: set[str]) -> list[str]:
    code_changed = any(
        name.startswith(CODE_PREFIXES) or name in CODE_FILES
        for name in changed
    )
    if not code_changed:
        return []
    return sorted(REQUIRED - changed)


def main() -> int:
    changed = {line.strip() for line in sys.stdin if line.strip()}
    if not changed:
        print("No files reported for this commit; fail closed.")
        return 2
    missing = validate(changed)
    if missing:
        print("Code commit missing AI-independent handoff checkpoint: " + ", ".join(missing), file=sys.stderr)
        return 1
    print("AI-independent handoff co-commit: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
