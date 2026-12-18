"""Offline signer rotation plan: prepare -> overlap -> retire; never handles private keys."""

from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from .signing_policy import SigningPolicy, SigningPolicyError, normalize_fingerprint

SCHEMA = "packsphere-signer-rotation-v1"


def _digest(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def create_plan(current: set[str], incoming: set[str]) -> dict:
    old = sorted({normalize_fingerprint(x) for x in current})
    new = sorted({normalize_fingerprint(x) for x in incoming})
    if not old or not new or set(old) & set(new):
        raise SigningPolicyError("Existing and replacement signer sets must be nonempty and disjoint")
    stages = [
        {"name": "overlap", "active": sorted(set(old) | set(new)), "retired": []},
        {"name": "retired", "active": new, "retired": old},
    ]
    base = {"schema": SCHEMA, "current": old, "replacement": new, "stages": stages}
    return {**base, "sha256": _digest(base)}


def validate_plan(plan: dict) -> dict:
    if not isinstance(plan, dict) or set(plan) != {"schema", "current", "replacement", "stages", "sha256"}:
        raise SigningPolicyError("Unrecognized rotation plan structure")
    if plan["schema"] != SCHEMA or not isinstance(plan["current"], list) or not isinstance(plan["replacement"], list):
        raise SigningPolicyError("Invalid rotation plan")
    expected = create_plan(set(plan["current"]), set(plan["replacement"]))
    if expected != plan:
        raise SigningPolicyError("Modified or noncanonical rotation plan")
    for stage in plan["stages"]:
        SigningPolicy(frozenset(stage["active"]), frozenset(stage["retired"]))
    return plan


def _load(path: Path) -> dict:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 65536 or st.st_size == 0:
            raise SigningPolicyError("Unsafe plan file")
        data = os.read(fd, 65537)
        if len(data) > 65536:
            raise SigningPolicyError("Oversized plan")
        return validate_plan(json.loads(data))
    finally:
        os.close(fd)


def _write_new(path: Path, plan: dict) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(plan, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="create a no-overwrite signer overlap/retirement plan")
    prep.add_argument("--current", required=True, help="comma-separated existing fingerprint(s)")
    prep.add_argument("--replacement", required=True, help="comma-separated new fingerprint(s)")
    prep.add_argument("--output", required=True)
    chk = sub.add_parser("verify", help="offline validation of a rotation plan")
    chk.add_argument("plan")
    stage = sub.add_parser("stage", help="print deployment environment variables for a stage")
    stage.add_argument("plan")
    stage.add_argument("--name", choices=["overlap", "retired"], required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            current = args.current.split(",")
            incoming = args.replacement.split(",")
            if any(not x or x.strip() != x for x in current + incoming):
                raise SigningPolicyError("Malformed signer list")
            _write_new(Path(args.output), create_plan(set(current), set(incoming)))
        else:
            plan = _load(Path(args.plan))
            if args.command == "verify":
                print("Rotation plan verified:", plan["sha256"])
            else:
                policy = next(s for s in plan["stages"] if s["name"] == args.name)
                print("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES=true")
                print("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE=" + ",".join(policy["active"]))
                print("PACKSPHERE_REPOSITORY_SIGNERS_RETIRED=" + ",".join(policy["retired"]))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"Signer rotation rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
