"""Fail-closed, evidence-bound production admission for three PackSphere domains.

No side effects or guessed environment state: evidence must be supplied by an
external, authorized verifier. This is NOT a distributed infrastructure test.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProductionGateError("Duplicate JSON property")
        result[key] = value
    return result


def _read_private_file(path, limit, *, private=False):
    """Read a stable regular inode without following symlinks or hardlinks."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        before = os.fstat(fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size > limit
            or (private and before.st_mode & 0o077)
        ):
            raise ProductionGateError("Unsafe evidence or key file")
        raw = bytearray()
        while len(raw) <= limit:
            block = os.read(fd, min(65536, limit + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
        after = os.fstat(fd)
        if (
            len(raw) > limit
            or len(raw) != before.st_size
            or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_nlink)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_nlink)
        ):
            raise ProductionGateError("File changed during verification")
        path_stat = os.lstat(path)
        if (path_stat.st_dev, path_stat.st_ino) != (before.st_dev, before.st_ino):
            raise ProductionGateError("File was replaced during verification")
        return bytes(raw)
    finally:
        os.close(fd)


REQUIRED = {
    "repository_security": ("signed_only", "apt_real_client", "dnf_real_client", "key_rotation", "audit_durable"),
    "disaster_recovery": ("consistent_capture", "postgres_restore", "s3_restore", "config_restore", "reentry_test"),
    "ha_billing": (
        "multiworker_failover",
        "split_brain_fencing",
        "invoice_lifecycle",
        "payment_provider",
        "payment_reconciliation",
    ),
}


class ProductionGateError(ValueError):
    pass


def authenticate_evidence(evidence: dict, secret: bytes) -> dict:
    """Attach an HMAC to canonical evidence; key material is never serialized."""
    if not isinstance(evidence, dict) or not isinstance(secret, bytes) or len(secret) < 32:
        raise ProductionGateError("HMAC key must contain at least 32 bytes")
    if "authentication" in evidence:
        raise ProductionGateError("Evidence already authenticated")
    canonical = json.dumps(evidence, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    signature = hmac.new(secret, canonical, hashlib.sha256).hexdigest()
    return {**evidence, "authentication": {"algorithm": "HMAC-SHA256", "signature": signature}}


def verify_evidence_authentication(evidence: dict, secret: bytes) -> None:
    """Fail closed when the report/evidence manifest was modified or unauthenticated."""
    if not isinstance(evidence, dict) or not isinstance(secret, bytes) or len(secret) < 32:
        raise ProductionGateError("Invalid authenticated evidence parameters")
    auth = evidence.get("authentication")
    if not isinstance(auth, dict) or set(auth) != {"algorithm", "signature"} or auth["algorithm"] != "HMAC-SHA256":
        raise ProductionGateError("Authenticated evidence is required")
    signature = auth["signature"]
    if not isinstance(signature, str) or len(signature) != 64 or any(c not in "0123456789abcdef" for c in signature):
        raise ProductionGateError("Invalid evidence signature")
    unsigned = {key: value for key, value in evidence.items() if key != "authentication"}
    try:
        canonical = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProductionGateError("Malformed evidence content") from exc
    expected = hmac.new(secret, canonical, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ProductionGateError("Evidence authentication failed")


def _parse_time(value):
    if not isinstance(value, str):
        raise ProductionGateError("Evidence timestamp missing")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProductionGateError("Invalid evidence timestamp") from exc
    if dt.tzinfo is None:
        raise ProductionGateError("Timestamp must contain timezone")
    return dt.astimezone(timezone.utc)


def evaluate(
    evidence: dict,
    *,
    now: datetime | None = None,
    max_age_days: int = 30,
    report_dir: Path | None = None,
    require_reports: bool = False,
) -> dict:
    """Evaluate bounded, independently supplied verification evidence.

    An assertion is accepted only when it identifies a concrete verifier, run,
    immutable report digest and successful outcome; stale/future evidence fails.
    """
    if require_reports and report_dir is None:
        raise ProductionGateError("Strict admission requires report_dir")
    if not isinstance(evidence, dict) or max_age_days <= 0:
        raise ProductionGateError("Invalid gate parameters")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ProductionGateError("Clock must be timezone-aware")
    now = now.astimezone(timezone.utc)
    if report_dir is not None:
        report_dir = Path(report_dir).resolve(strict=True)
        if not report_dir.is_dir():
            raise ProductionGateError("Report directory is not a directory")
    results = {}
    for domain, checks in REQUIRED.items():
        domain_rows = evidence.get(domain)
        if not isinstance(domain_rows, dict):
            domain_rows = {}
        missing = []
        for check in checks:
            row = domain_rows.get(check)
            if not isinstance(row, dict) or row.get("passed") is not True:
                missing.append(check)
                continue
            if (
                not isinstance(row.get("verifier"), str)
                or not row["verifier"].strip()
                or not isinstance(row.get("run_id"), str)
                or not row["run_id"].strip()
                or not isinstance(row.get("sha256"), str)
                or len(row["sha256"]) != 64
                or any(c not in "0123456789abcdefABCDEF" for c in row["sha256"])
            ):
                missing.append(check)
                continue
            try:
                timestamp = _parse_time(row.get("verified_at"))
            except ProductionGateError:
                missing.append(check)
                continue
            if report_dir is not None:
                # A digest alone is an assertion, not evidence. Bind each claim to
                # the actual bytes of a bounded, regular report file.
                report_name = row.get("report_file")
                if (
                    not isinstance(report_name, str)
                    or not report_name
                    or Path(report_name).name != report_name
                    or report_name in (".", "..")
                ):
                    missing.append(check)
                    continue
                candidate = report_dir / report_name
                try:
                    content = _read_private_file(candidate, 8 * 1024 * 1024)
                    if hashlib.sha256(content).hexdigest() != row["sha256"].lower():
                        raise ProductionGateError("Report checksum mismatch")
                except (OSError, ProductionGateError):
                    missing.append(check)
                    continue
            age = (now - timestamp).total_seconds()
            if age < 0 or age > max_age_days * 86400:
                missing.append(check)
        results[domain] = {"ready": not missing, "missing_or_invalid": missing}
    canonical = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    return {
        "ready": all(row["ready"] for row in results.values()),
        "domains": results,
        "assessment_sha256": hashlib.sha256(canonical).hexdigest(),
        "note": "Evidence gate only; verification reports must be validated by operators independently.",
    }


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description="Fail-closed production evidence gate (read-only)")
    parser.add_argument("evidence", type=Path, help="JSON from independently authorized verifiers")
    parser.add_argument("--report-dir", type=Path, help="Verify the actual report files against evidence digests")
    parser.add_argument("--strict", action="store_true", help="Reject assertion-only evidence; require --report-dir")
    parser.add_argument(
        "--authentication-key-file",
        type=Path,
        help="Require HMAC-SHA256 authentication of the complete evidence (key file >=32 bytes)",
    )
    args = parser.parse_args(argv)
    try:
        raw = _read_private_file(args.evidence, 1024 * 1024)
        evidence = json.loads(
            raw,
            object_pairs_hook=_unique_object,
            parse_constant=lambda value: (_ for _ in ()).throw(ProductionGateError("Nonfinite JSON number")),
        )
        if args.authentication_key_file is not None:
            secret = _read_private_file(args.authentication_key_file, 4096, private=True)
            if len(secret) < 32:
                raise ProductionGateError("Authentication key is too short")
            verify_evidence_authentication(evidence, secret)
        report = evaluate(evidence, report_dir=args.report_dir, require_reports=args.strict)
    except (OSError, ValueError, UnicodeError) as exc:
        print(json.dumps({"ready": False, "error": str(exc)}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
