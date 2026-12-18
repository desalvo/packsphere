"""Authenticated timing and history for offline recovery rehearsals.

Elapsed time covers the local rehearsal only. It is not a production RTO/RPO
measurement, an online database restore or proof of distributed failover.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import statistics
import time
import uuid

from . import recovery_drill
from .production_gates import _read_private_file, _unique_object

FORMAT = "packsphere-offline-recovery-benchmark-v1"
MAX_BYTES = 1024 * 1024
MAX_HISTORY = 1000
LIMIT = "Offline rehearsal timing only; no production RTO, RPO or distributed DR certification."


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _number(value):
    return type(value) in (int, float) and 0 <= value <= 315360000 and math.isfinite(value)


def _digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _validate(payload):
    fields = {
        "format",
        "run_id",
        "started_at",
        "elapsed_seconds",
        "budget_seconds",
        "within_budget",
        "bundle_sha256",
        "staged_files",
        "s3_inventory_objects",
        "services_activated",
        "secrets_activated",
        "s3_restored",
        "postgres_imported",
        "ready_for_manual_activation",
        "scope",
    }
    if not isinstance(payload, dict) or set(payload) != fields or payload["format"] != FORMAT:
        raise ValueError("Invalid benchmark schema")
    try:
        if str(uuid.UUID(payload["run_id"])) != payload["run_id"]:
            raise ValueError("Invalid benchmark run ID")
        stamp = datetime.fromisoformat(payload["started_at"])
        if stamp.tzinfo is None or stamp.utcoffset().total_seconds() != 0 or stamp.isoformat() != payload["started_at"]:
            raise ValueError("Benchmark timestamp must be UTC")
    except (TypeError, AttributeError) as exc:
        raise ValueError("Invalid benchmark identity or timestamp") from exc
    if (
        not _number(payload["elapsed_seconds"])
        or not _number(payload["budget_seconds"])
        or payload["budget_seconds"] == 0
    ):
        raise ValueError("Invalid benchmark timing")
    if type(payload["within_budget"]) is not bool or payload["within_budget"] != (
        payload["elapsed_seconds"] <= payload["budget_seconds"]
    ):
        raise ValueError("Inconsistent benchmark budget result")
    if not _digest(payload["bundle_sha256"]):
        raise ValueError("Invalid source bundle digest")
    if any(type(payload[k]) is not int or payload[k] < 0 for k in ("staged_files", "s3_inventory_objects")):
        raise ValueError("Invalid benchmark inventory counts")
    if any(
        payload[k] is not False
        for k in (
            "services_activated",
            "secrets_activated",
            "s3_restored",
            "postgres_imported",
            "ready_for_manual_activation",
        )
    ):
        raise ValueError("Offline benchmark cannot assert activation or remote restore")
    if payload["scope"] != LIMIT:
        raise ValueError("Invalid benchmark scope")


def _key(path):
    key = _read_private_file(path, 4096, private=True)
    if not 32 <= len(key) <= 4096:
        raise ValueError("HMAC key must contain 32–4096 bytes")
    return key


def _seal(payload, key):
    _validate(payload)
    return {"payload": payload, "hmac_sha256": hmac.new(key, _canonical(payload), hashlib.sha256).hexdigest()}


def verify(path, *, hmac_key_file):
    """Authenticate and validate a bounded, pinned report without side effects."""
    return _verify(path, _key(hmac_key_file))


def _verify(path, key):
    raw = _read_private_file(path, MAX_BYTES)

    def reject_constant(value):
        raise ValueError("Nonfinite benchmark JSON number")

    report = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=reject_constant)
    if not isinstance(report, dict) or set(report) != {"payload", "hmac_sha256"} or not _digest(report["hmac_sha256"]):
        raise ValueError("Invalid authenticated benchmark envelope")
    expected = hmac.new(key, _canonical(report["payload"]), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, report["hmac_sha256"]):
        raise ValueError("Benchmark authentication failed")
    _validate(report["payload"])
    return report["payload"]


def _publish(report, target):
    """Atomic no-replace publication of a fully fsynced private file."""
    target = Path(target).absolute()
    # Pin the publication directory throughout the operation.
    parent = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporary = ".benchmark-" + uuid.uuid4().hex + ".tmp"
    identity = os.fstat(parent)

    def check_parent():
        current = os.stat(target.parent, follow_symlinks=False)
        if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino):
            raise ValueError("Benchmark publication directory changed")

    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(_canonical(report) + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            check_parent()
            os.link(temporary, target.name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
        finally:
            os.unlink(temporary, dir_fd=parent)
        os.fsync(parent)
        check_parent()
    finally:
        os.close(parent)


def run(
    attestation,
    bundle,
    s3_export,
    destination,
    report_path,
    *,
    budget_seconds,
    hmac_key_file,
    bucket_configuration=None,
):
    """Measure authenticated offline staging; retain the stage for inspection."""
    if not _number(budget_seconds) or budget_seconds == 0:
        raise ValueError("A positive finite rehearsal budget is required")
    key = _key(hmac_key_file)  # admission before any staging
    report_path = Path(report_path).absolute()
    if report_path.exists() or report_path.is_symlink():
        raise FileExistsError("Benchmark report must be new")
    if not report_path.parent.is_dir():
        raise ValueError("Benchmark report directory must exist")
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.monotonic()
    result = recovery_drill.rehearse(
        attestation,
        bundle,
        s3_export,
        destination,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=True,
    )
    elapsed = time.monotonic() - started
    if not hmac.compare_digest(key, _key(hmac_key_file)):
        raise ValueError("HMAC key changed during rehearsal")
    if result.get("rehearsal_verified") is not True:
        raise ValueError("Rehearsal did not verify")
    payload = {
        "format": FORMAT,
        "run_id": str(uuid.uuid4()),
        "started_at": started_at,
        "elapsed_seconds": elapsed,
        "budget_seconds": budget_seconds,
        "within_budget": elapsed <= budget_seconds,
        "bundle_sha256": result["bundle_sha256"],
        "staged_files": result["staged_files"],
        "s3_inventory_objects": result["s3_inventory_objects"],
        "scope": LIMIT,
    }
    for name in (
        "services_activated",
        "secrets_activated",
        "s3_restored",
        "postgres_imported",
        "ready_for_manual_activation",
    ):
        payload[name] = result[name]
    _publish(_seal(payload, key), report_path)
    return payload


def history(paths, *, hmac_key_file, expected_bundle_sha256=None):
    """Summarize supplied reports; reject duplicate runs and mixed source bundles."""
    if expected_bundle_sha256 is not None and not _digest(expected_bundle_sha256):
        raise ValueError("Invalid expected bundle digest")
    key = _key(hmac_key_file)
    rows, identities, bundle = [], set(), expected_bundle_sha256
    for path in paths:
        if len(rows) >= MAX_HISTORY:
            raise ValueError("Benchmark history exceeds limit")
        row = _verify(path, key)
        if row["run_id"] in identities:
            raise ValueError("Duplicate benchmark run")
        identities.add(row["run_id"])
        if bundle is None:
            bundle = row["bundle_sha256"]
        if row["bundle_sha256"] != bundle:
            raise ValueError("Cannot compare different source bundles")
        rows.append(row)
    if not rows:
        raise ValueError("Benchmark history is empty")
    rows.sort(key=lambda row: (datetime.fromisoformat(row["started_at"]), row["run_id"]))
    durations = [row["elapsed_seconds"] for row in rows]
    return {
        "format": "packsphere-offline-recovery-history-v1",
        "runs": len(rows),
        "bundle_sha256": bundle,
        "median_seconds": statistics.median(durations),
        "worst_seconds": max(durations),
        "best_seconds": min(durations),
        "over_budget_runs": sum(not row["within_budget"] for row in rows),
        "latest": rows[-1],
        "scope": LIMIT,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    capture = sub.add_parser("run")
    for name in ("attestation", "bundle", "s3_export", "destination", "report"):
        capture.add_argument(name)
    capture.add_argument("--budget-seconds", required=True, type=float)
    capture.add_argument("--bucket-configuration")
    check = sub.add_parser("verify")
    check.add_argument("report")
    aggregate = sub.add_parser("history")
    aggregate.add_argument("reports", nargs="+")
    aggregate.add_argument("--expected-bundle-sha256")
    for command in (capture, check, aggregate):
        command.add_argument("--hmac-key-file", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "run":
            result = run(
                args.attestation,
                args.bundle,
                args.s3_export,
                args.destination,
                args.report,
                budget_seconds=args.budget_seconds,
                hmac_key_file=args.hmac_key_file,
                bucket_configuration=args.bucket_configuration,
            )
        elif args.action == "verify":
            result = verify(args.report, hmac_key_file=args.hmac_key_file)
        else:
            result = history(
                args.reports, hmac_key_file=args.hmac_key_file, expected_bundle_sha256=args.expected_bundle_sha256
            )
    except (ValueError, OSError, TypeError, KeyError, OverflowError):
        # Input paths may include sensitive details; do not echo parser exceptions.
        print(json.dumps({"verified": False, "error": "Benchmark validation or execution failed"}))
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 1 if result.get("within_budget") is False or result.get("over_budget_runs", 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
