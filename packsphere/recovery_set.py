"""Attest a single operator-quiesced offline DB/POSIX bundle and S3 export.

This does NOT make a live/atomic snapshot. The operator is responsible for
quiescing all writers before *either* component is captured.
"""

from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
import tempfile

FORMAT = "packsphere-coordinated-offline-set-v1"
CHUNK = 1024 * 1024


class RecoverySetError(ValueError):
    pass


def _regular(path):
    p = Path(path)
    s = p.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise RecoverySetError("Expected regular non-hardlinked file")
    return p


def _read_pinned(path, *, maximum=None, digest=False):
    """Read a stable, single-link regular file without following link swaps."""
    path = Path(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)

        def identity(st):
            return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink)

        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise RecoverySetError("Expected regular non-hardlinked file")
        if maximum is not None and before.st_size > maximum:
            raise RecoverySetError("File exceeds size limit")
        hasher = hashlib.sha256() if digest else None
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if maximum is not None and total > maximum:
                raise RecoverySetError("File exceeds size limit")
            if digest:
                hasher.update(chunk)
            else:
                chunks.append(chunk)
        after = os.fstat(fd)
        try:
            pathname = path.lstat()
        except FileNotFoundError as exc:
            raise RecoverySetError("File was replaced during verification") from exc
        if identity(before) != identity(after) or identity(after) != identity(pathname) or total != before.st_size:
            raise RecoverySetError("File changed during verification")
        return hasher.hexdigest() if digest else b"".join(chunks)
    finally:
        os.close(fd)


def _sha(path):
    return _read_pinned(path, digest=True)


def _scan_s3(root):
    """Verify all bytes, not merely the S3 manifest itself."""
    from .s3_recovery import verify_export, MANIFEST

    root = Path(root)
    summary = verify_export(root)
    return {"manifest_sha256": _sha(root / MANIFEST), **summary}


def _auth_payload(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _key_material(key_file):
    source = _regular(key_file)
    if source.stat().st_size < 32 or source.stat().st_size > 4096:
        raise RecoverySetError("Attestation HMAC key must contain 32–4096 bytes")
    if source.stat().st_mode & 0o077:
        raise RecoverySetError("Attestation HMAC key must not be group/world accessible")
    key = _read_pinned(source, maximum=4096)
    if not 32 <= len(key) <= 4096:
        raise RecoverySetError("Attestation HMAC key must contain 32–4096 bytes")
    return key


def create(bundle, s3_export, destination, *, writers_stopped=False, bucket_configuration=None, hmac_key_file=None):
    from .offline_bundle import verify as verify_bundle

    if not writers_stopped:
        raise RecoverySetError("Acknowledge --writers-stopped for both captures")
    bundle = _regular(bundle).absolute()
    root = Path(s3_export).absolute()
    target = Path(destination).absolute()
    if target.exists() or target.is_symlink():
        raise FileExistsError("Attestation destination exists")
    if not target.parent.is_dir() or target.parent.is_symlink():
        raise RecoverySetError("Invalid destination parent")
    if target.parent == root or root in target.parents:
        raise RecoverySetError("Attestation must be stored outside the export")
    verify_bundle(bundle)
    checked = _scan_s3(root)
    result = {
        "format": FORMAT,
        "writers_stopped_acknowledged": True,
        "bundle": {"filename": bundle.name, "bytes": bundle.stat().st_size, "sha256": _sha(bundle)},
        "s3": checked,
    }
    if bucket_configuration is not None:
        from .s3_bucket_configuration import verify as verify_bucket_config

        config_path = _regular(bucket_configuration)
        config = verify_bucket_config(config_path)
        result["bucket_configuration"] = {
            "bucket": config["bucket"],
            "sha256": _sha(config_path),
            "bytes": config_path.stat().st_size,
        }
    if hmac_key_file is not None:
        key = _key_material(hmac_key_file)
        result["authentication"] = {
            "algorithm": "hmac-sha256",
            "digest": hmac.new(key, _auth_payload(result), hashlib.sha256).hexdigest(),
        }
    payload = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".packsphere-set-")
    try:
        with os.fdopen(fd, "wb") as output:
            os.fchmod(output.fileno(), 0o600)
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, target, follow_symlinks=False)
        directory_fd = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return result


def verify(
    attestation, bundle, s3_export, *, bucket_configuration=None, hmac_key_file=None, require_authentication=False
):
    # Admission and content verification are separate. The producer must check
    # every byte while the durable incomplete marker still blocks all readers.
    source = _regular(attestation)
    marker = source.parent / ".capture-incomplete"

    def require_finalized():
        try:
            marker.lstat()
        except FileNotFoundError:
            return
        raise RecoverySetError("Coordinated capture is incomplete; refuse recovery")

    require_finalized()
    result = _verify_contents(
        source,
        bundle,
        s3_export,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    require_finalized()
    return result


def _verify_contents(
    attestation, bundle, s3_export, *, bucket_configuration=None, hmac_key_file=None, require_authentication=False
):
    """Check all staged content before publication. Recovery callers use verify()."""
    from .offline_bundle import verify as verify_bundle

    source = _regular(attestation)
    obj = json.loads(_read_pinned(source, maximum=65536).decode("utf-8"))
    if not isinstance(obj, dict) or obj.get("format") != FORMAT or obj.get("writers_stopped_acknowledged") is not True:
        raise RecoverySetError("Invalid attestation")
    allowed = {"format", "writers_stopped_acknowledged", "bundle", "s3", "bucket_configuration", "authentication"}
    if not set(obj).issubset(allowed):
        raise RecoverySetError("Unexpected attestation fields")
    auth = obj.get("authentication")
    if require_authentication or hmac_key_file is not None or auth is not None:
        if hmac_key_file is None:
            raise RecoverySetError("Authenticated recovery set requires HMAC key")
        if not isinstance(auth, dict) or set(auth) != {"algorithm", "digest"} or auth["algorithm"] != "hmac-sha256":
            raise RecoverySetError("Invalid or missing recovery-set authentication")
        unsigned = dict(obj)
        del unsigned["authentication"]
        expected = hmac.new(_key_material(hmac_key_file), _auth_payload(unsigned), hashlib.sha256).hexdigest()
        if not isinstance(auth["digest"], str) or not hmac.compare_digest(expected, auth["digest"]):
            raise RecoverySetError("Recovery-set authentication failed")
    _regular(bundle)
    bundle_obj = obj.get("bundle")
    if not isinstance(bundle_obj, dict) or set(bundle_obj) != {"filename", "bytes", "sha256"}:
        raise RecoverySetError("Invalid bundle entry")
    if (
        bundle_obj["filename"] != Path(bundle).name
        or type(bundle_obj["bytes"]) is not int
        or bundle_obj["bytes"] != Path(bundle).stat().st_size
        or bundle_obj["sha256"] != _sha(bundle)
    ):
        raise RecoverySetError("Bundle is different from attested copy")
    verify_bundle(bundle)
    checked = _scan_s3(s3_export)
    if not isinstance(obj.get("s3"), dict) or obj["s3"] != checked:
        raise RecoverySetError("S3 export differs from attested copy")
    conf_info = obj.get("bucket_configuration")
    if conf_info is not None:
        if (
            bucket_configuration is None
            or not isinstance(conf_info, dict)
            or set(conf_info) != {"bucket", "sha256", "bytes"}
        ):
            raise RecoverySetError("Attested bucket configuration is required")
        from .s3_bucket_configuration import verify as verify_bucket_config

        config_path = _regular(bucket_configuration)
        conf = verify_bucket_config(config_path)
        if conf_info != {"bucket": conf["bucket"], "sha256": _sha(config_path), "bytes": config_path.stat().st_size}:
            raise RecoverySetError("Bucket configuration differs from attested copy")
    elif bucket_configuration is not None:
        raise RecoverySetError("Unattested bucket configuration cannot be accepted")
    return {
        "verified": True,
        "s3_objects": checked["objects"],
        "s3_bytes": checked["total_bytes"],
        "bundle_sha256": bundle_obj["sha256"],
        "bucket_configuration": conf_info,
    }


def preflight(
    attestation,
    bundle,
    s3_export,
    client,
    bucket,
    *,
    strict=False,
    bucket_configuration=None,
    hmac_key_file=None,
    require_authentication=False,
):
    """Verify a coordinated offline set and inspect the S3 restore destination.

    This is read-only: never import a database, change files, or mutate S3.
    It is a prerequisite check, NOT proof of a consistent online snapshot.
    """
    from .s3_recovery import verify_target_s3

    certified = verify(
        attestation,
        bundle,
        s3_export,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    if certified.get("bucket_configuration") and certified["bucket_configuration"]["bucket"] != bucket:
        raise RecoverySetError("Target bucket identity differs from attestation")
    target = verify_target_s3(client, bucket, s3_export, strict=strict)
    if target["verified"] + target["missing"] != certified["s3_objects"]:
        raise RecoverySetError("S3 destination inventory does not match recovery set")
    # Refuse a mixed/partially populated destination by default; operators
    # can explicitly resume using packsphere-s3-recovery restore --resume.
    state = "empty" if target["verified"] == 0 else ("complete" if target["complete"] else "partial")
    if strict and not target["complete"] and target.get("unexpected", 0):
        raise RecoverySetError("Unexpected destination objects")
    return {
        "recovery_set_verified": True,
        "destination_state": state,
        "destination_objects_verified": target["verified"],
        "destination_objects_missing": target["missing"],
        "s3_objects": certified["s3_objects"],
        "action": "restore" if state == "empty" else ("verify" if state == "complete" else "resume"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline DB/POSIX + S3 recovery-set attestation")
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("create")
    make.add_argument("bundle")
    make.add_argument("s3_export")
    make.add_argument("attestation")
    make.add_argument("--writers-stopped", action="store_true")
    make.add_argument("--bucket-configuration")
    make.add_argument("--hmac-key-file")
    check = sub.add_parser("verify")
    check.add_argument("attestation")
    check.add_argument("bundle")
    check.add_argument("s3_export")
    check.add_argument("--bucket-configuration")
    check.add_argument("--hmac-key-file")
    check.add_argument("--require-authentication", action="store_true")
    pre = sub.add_parser("preflight")
    pre.add_argument("attestation")
    pre.add_argument("bundle")
    pre.add_argument("s3_export")
    pre.add_argument("bucket")
    pre.add_argument("--endpoint-url")
    pre.add_argument("--strict", action="store_true")
    pre.add_argument("--bucket-configuration")
    pre.add_argument("--hmac-key-file")
    pre.add_argument("--require-authentication", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "create":
            output = create(
                args.bundle,
                args.s3_export,
                args.attestation,
                writers_stopped=args.writers_stopped,
                bucket_configuration=args.bucket_configuration,
                hmac_key_file=args.hmac_key_file,
            )
        elif args.action == "preflight":
            import boto3

            output = preflight(
                args.attestation,
                args.bundle,
                args.s3_export,
                boto3.client("s3", endpoint_url=args.endpoint_url),
                args.bucket,
                strict=args.strict,
                bucket_configuration=args.bucket_configuration,
                hmac_key_file=args.hmac_key_file,
                require_authentication=args.require_authentication,
            )
        else:
            output = verify(
                args.attestation,
                args.bundle,
                args.s3_export,
                bucket_configuration=args.bucket_configuration,
                hmac_key_file=args.hmac_key_file,
                require_authentication=args.require_authentication,
            )
        print(json.dumps(output, sort_keys=True))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Recovery set failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
