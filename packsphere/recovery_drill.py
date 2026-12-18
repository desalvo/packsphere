"""End-to-end, offline disaster recovery rehearsal; never touches remote services.

A rehearsal exercises attestation, POSIX restoration, durable checkpoint and
activation gating. It deliberately cannot certify PostgreSQL or S3 failover.
"""

from __future__ import annotations

import argparse
import json
import hashlib
import os
import stat
from pathlib import Path

from . import recovery_run, recovery_readiness, recovery_set


def rehearse(
    attestation,
    bundle,
    s3_export,
    destination,
    *,
    bucket_configuration=None,
    hmac_key_file=None,
    require_authentication=False,
):
    """Stage into a *new* directory, verify its checkpoint and deny activation.

    Stage is deliberately retained even on failed verification for incident review.
    Caller must use a separate empty destination for each rehearsal.
    """
    root = Path(destination).absolute()
    if root.exists() or root.is_symlink():
        raise FileExistsError("Rehearsal destination must be new")
    certified = recovery_set.verify(
        attestation,
        bundle,
        s3_export,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    result = recovery_run.stage(
        attestation,
        bundle,
        s3_export,
        root,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    checkpoint = recovery_run._verify_checkpoint(root, certified)
    gate = recovery_readiness.assess(
        attestation,
        bundle,
        s3_export,
        root,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    if gate["ready_for_manual_activation"] or gate["activation_performed"]:
        raise ValueError("Offline rehearsal must never permit activation")
    return {
        "format": "packsphere-recovery-drill-v1",
        "rehearsal_verified": True,
        "stage": str(root),
        "bundle_sha256": certified["bundle_sha256"],
        "s3_inventory_objects": certified["s3_objects"],
        "staged_files": len(checkpoint["files"]),
        "postgres_imported": result["database_imported"],
        "s3_restored": False,
        "secrets_activated": False,
        "services_activated": False,
        "ready_for_manual_activation": False,
        "limits": [
            "No PostgreSQL import or online DB consistency proof",
            "No S3 object/configuration restoration or remote verification",
            "No external writer isolation, failover, or service activation",
        ],
    }


REPORT_FORMAT = "packsphere-recovery-drill-report-v1"
MAX_REPORT_BYTES = 1024 * 1024


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def write_report(result, path):
    """Write an exclusively created, durable, tamper-evident offline drill result."""
    if (
        not isinstance(result, dict)
        or result.get("format") != "packsphere-recovery-drill-v1"
        or result.get("rehearsal_verified") is not True
    ):
        raise ValueError("A successfully verified rehearsal is required")
    if (
        result.get("services_activated") is not False
        or result.get("secrets_activated") is not False
        or result.get("s3_restored") is not False
    ):
        raise ValueError("A rehearsal report must not assert external activation")
    report = {"format": REPORT_FORMAT, "result": result}
    report["sha256"] = hashlib.sha256(_canonical(report)).hexdigest()
    data = _canonical(report) + b"\n"
    if len(data) > MAX_REPORT_BYTES:
        raise ValueError("Report is too large")
    target = Path(path)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        parent_fd = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    except BaseException:
        try:
            target.unlink()
        except OSError:
            pass
        raise
    return report


def verify_report(path):
    """Check structure, digest and offline non-activation claims without changing files."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_REPORT_BYTES or info.st_size < 20:
            raise ValueError("Unsafe or oversized drill report")
        raw = handle.read(MAX_REPORT_BYTES + 1)
        if len(raw) > MAX_REPORT_BYTES or len(raw) != info.st_size:
            raise ValueError("Unstable drill report")
        if os.fstat(handle.fileno()).st_mtime_ns != info.st_mtime_ns:
            raise ValueError("Drill report changed during read")
    report = json.loads(raw)
    if (
        not isinstance(report, dict)
        or set(report) != {"format", "result", "sha256"}
        or report["format"] != REPORT_FORMAT
    ):
        raise ValueError("Invalid drill report schema")
    result = report["result"]
    if (
        not isinstance(result, dict)
        or result.get("format") != "packsphere-recovery-drill-v1"
        or result.get("rehearsal_verified") is not True
    ):
        raise ValueError("Invalid rehearsal result")
    if any(
        result.get(k) is not False
        for k in ("services_activated", "secrets_activated", "s3_restored", "ready_for_manual_activation")
    ):
        raise ValueError("Offline rehearsal must not assert activation")
    expected = hashlib.sha256(_canonical({"format": REPORT_FORMAT, "result": result})).hexdigest()
    if not isinstance(report["sha256"], str) or not __import__("hmac").compare_digest(expected, report["sha256"]):
        raise ValueError("Drill report integrity check failed")
    if raw != _canonical(report) + b"\n":
        raise ValueError("Non-canonical drill report")
    return report


def main(argv=None):
    if argv is None:
        import sys

        argv = sys.argv[1:]
    if len(argv) == 2 and argv[0] == "verify-report":
        try:
            report = verify_report(argv[1])
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Drill report verification failed: {exc}") from exc
        print(json.dumps({"verified": True, "sha256": report["sha256"]}, sort_keys=True))
        return 0
    parser = argparse.ArgumentParser(description="Offline, non-activating disaster recovery rehearsal")
    parser.add_argument("attestation")
    parser.add_argument("bundle")
    parser.add_argument("s3_export")
    parser.add_argument("destination")
    parser.add_argument("--bucket-configuration")
    parser.add_argument("--report", help="Export durable, offline-verifiable rehearsal report")
    parser.add_argument("--hmac-key-file")
    parser.add_argument("--require-authentication", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = rehearse(
            args.attestation,
            args.bundle,
            args.s3_export,
            args.destination,
            bucket_configuration=args.bucket_configuration,
            hmac_key_file=args.hmac_key_file,
            require_authentication=args.require_authentication,
        )
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, f"Recovery rehearsal failed: {exc}\n")
    if args.report:
        try:
            write_report(result, args.report)
        except (OSError, ValueError, TypeError) as exc:
            parser.exit(2, f"Drill report export failed: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
