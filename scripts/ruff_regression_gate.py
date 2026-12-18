#!/usr/bin/env python3
"""Reject new Ruff violations against a temporary per-file audited baseline.

This is NOT a clean lint result. Tag/release workflow must run full ruff check .
"""

from __future__ import annotations

import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "docs" / "validation" / "ruff-legacy-baseline.json"


def diagnostics(raw: list[dict]) -> collections.Counter[tuple[str, str, str]]:
    counts: collections.Counter[tuple[str, str, str]] = collections.Counter()
    for issue in raw:
        path = Path(issue["filename"])
        try:
            relative = path.relative_to(ROOT).as_posix()
        except ValueError:
            relative = issue["filename"].replace("\\", "/").removeprefix("./")
        message = issue["message"]
        if issue["code"] == "F811":
            # The JSON renderer adds an explanatory clause that is absent
            # from the human-readable header used to capture our baseline.
            message = re.sub(r": `[^`]+` redefined here$", "", message)
            message = re.sub(r"from line \d+", "from line *", message)
        counts[(relative, issue["code"], message)] += 1
    return counts


def verify(expected: collections.Counter, actual: collections.Counter) -> list[str]:
    return [
        f"{path} [{code}] {message}: +{count - expected[(path, code, message)]} new"
        for (path, code, message), count in sorted(actual.items())
        if count > expected[(path, code, message)]
    ]


def main() -> int:
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    if data["schema_version"] != 1:
        raise ValueError("Unsupported Ruff baseline format")
    old = collections.Counter({(v["path"], v["code"], v["message"]): v["count"] for v in data["violations"]})
    if sum(old.values()) != data["total"]:
        raise ValueError("Ruff baseline count mismatch")
    result = subprocess.run(  # noqa: S603 - fixed CLI, no shell or user-controlled arguments
        ["ruff", "check", ".", "--output-format", "json"],  # noqa: S607 - fixed CLI, no untrusted argument
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode not in (0, 1):
        print(result.stderr, file=sys.stderr)
        return 2
    try:
        current = diagnostics(json.loads(result.stdout))
    except (ValueError, KeyError) as exc:
        print(f"Invalid Ruff JSON: {exc}", file=sys.stderr)
        return 2
    extra = verify(old, current)
    print(
        f"Ruff debt: baseline {sum(old.values())}; current {sum(current.values())}; "
        f"new issue classes or increases: {len(extra)}"
    )
    if extra:
        for message in extra[:100]:
            print(message, file=sys.stderr)
        print("Ruff regression gate FAILED. Fix violations, do not increase baseline.", file=sys.stderr)
        return 1
    print("Ruff regression gate PASS (existing lint debt remains; release gate is stricter).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
