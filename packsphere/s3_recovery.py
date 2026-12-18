"""Offline, fail-closed S3 tenant-blob export and verification.

Requires a quiesced source to capture a coherent snapshot with its database.
Does not copy database, OCI objects, Kubernetes Secrets or live S3 writes.
"""

from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path
from pathlib import PurePosixPath

KEY = re.compile(r"tenants/[1-9][0-9]*/blobs/sha256/([0-9a-f]{2})/([0-9a-f]{64})\Z")
MANIFEST = "MANIFEST.json"


class RecoveryError(RuntimeError):
    pass


class _BoundedWriter:
    """Enforce the listed per-object size while bytes are received, not afterwards."""

    def __init__(self, stream, expected, assert_freeze=None):
        self.assert_freeze = assert_freeze
        self.stream = stream
        self.expected = expected
        self.received = 0

    def write(self, data):
        if self.assert_freeze is not None:
            self.assert_freeze()
        if self.received + len(data) > self.expected:
            raise RecoveryError("S3 download exceeded declared object size")
        count = self.stream.write(data)
        self.received += count
        return count

    def __getattr__(self, name):
        return getattr(self.stream, name)


def _hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as inp:
        for chunk in iter(lambda: inp.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _key_ok(key):
    m = KEY.fullmatch(key)
    return bool(m and m.group(1) == m.group(2)[:2])


FULL_FORMAT = "packsphere-s3-full-bucket-v2"
LEGACY_FORMAT = "packsphere-s3-tenant-blobs-v1"


def _full_key_ok(key):
    """Accept safe opaque S3 paths only, never filesystem traversal or reserved names."""
    if not isinstance(key, str) or not key or len(key) > 2048 or "\\" in key or "\x00" in key:
        return False
    parts = key.split("/")
    if any(not part or part in (".", "..") for part in parts):
        return False
    if parts[0] in (MANIFEST, ".INCOMPLETE"):
        return False
    return PurePosixPath(key).as_posix() == key


def _inventory_format(root):
    location = root / MANIFEST
    if location.is_symlink() or not location.is_file():
        raise RecoveryError("Missing manifest")
    try:
        fmt = json.loads(location.read_text(encoding="utf-8")).get("format")
    except (OSError, ValueError, AttributeError) as exc:
        raise RecoveryError("Invalid export manifest") from exc
    if fmt not in (FULL_FORMAT, LEGACY_FORMAT):
        raise RecoveryError("Invalid export format")
    return fmt


def _valid_key(key, fmt):
    return _key_ok(key) if fmt == LEGACY_FORMAT else _full_key_ok(key)


def _inventory_prefix(fmt):
    return "tenants/" if fmt == LEGACY_FORMAT else ""


def _safe_dir(root):
    root = Path(root)
    if root.is_symlink() or (root.exists() and (not root.is_dir() or any(root.iterdir()))):
        raise RecoveryError("Destination must be new or an empty real directory")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(root, 0o700)
    return root


def export_s3(
    client,
    bucket,
    destination,
    *,
    prefix="tenants/",
    max_objects=100000,
    max_bytes=100 * 1024**3,
    verify_source_after=False,
    all_namespaces=False,
    assert_freeze=None,
):
    if all_namespaces:
        if prefix not in ("tenants/", ""):
            raise RecoveryError("Full-bucket recovery requires an unfiltered object namespace")
        prefix = ""
    elif prefix != "tenants/":
        raise RecoveryError("Only complete tenant blob snapshots supported by default")
    fmt = FULL_FORMAT if all_namespaces else LEGACY_FORMAT
    root = _safe_dir(destination)
    rows = []
    total = 0
    seen = set()
    incomplete = root / ".INCOMPLETE"
    incomplete.write_text("Export in progress; do not restore\n", encoding="utf-8")
    os.chmod(incomplete, 0o600)
    try:
        continuation = None
        pagination_tokens = set()
        while True:
            if assert_freeze is not None:
                assert_freeze()
            params = {"Bucket": bucket, "Prefix": prefix, "MaxKeys": 1000}
            if continuation:
                params["ContinuationToken"] = continuation
            response = client.list_objects_v2(**params)
            for item in response.get("Contents", []):
                if assert_freeze is not None:
                    assert_freeze()
                key = item["Key"]
                if (
                    not _valid_key(key, fmt)
                    or key in seen
                    or any(other.startswith(key + "/") or key.startswith(other + "/") for other in seen)
                ):
                    raise RecoveryError("Unsafe, duplicate or colliding S3 key")
                seen.add(key)
                if len(rows) >= max_objects:
                    raise RecoveryError("Object count limit exceeded")
                expected = item.get("Size")
                if not isinstance(expected, int) or expected < 0 or total + expected > max_bytes:
                    raise RecoveryError("S3 export size limit exceeded")
                target = root.joinpath(*key.split("/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                if any(x.is_symlink() for x in (target, *target.parents) if x != root and root in x.parents):
                    raise RecoveryError("Symlink in destination")
                with target.open("xb") as fp:
                    os.chmod(target, 0o600)
                    bounded = _BoundedWriter(fp, expected, assert_freeze)
                    client.download_fileobj(bucket, key, bounded)
                    if assert_freeze is not None:
                        assert_freeze()
                    if bounded.received != expected:
                        raise RecoveryError("S3 download shorter than declared object size")
                    fp.flush()
                    os.fsync(fp.fileno())
                if target.stat().st_size != expected:
                    raise RecoveryError("S3 listing size mismatch")
                actual = _hash_file(target)
                if fmt == LEGACY_FORMAT and actual != key.rsplit("/", 1)[-1]:
                    raise RecoveryError("S3 object digest mismatch")
                rows.append({"key": key, "size": expected, "sha256": actual})
                total += expected
            if not response.get("IsTruncated"):
                break
            continuation = response.get("NextContinuationToken")
            if not continuation or continuation in pagination_tokens:
                raise RecoveryError("Invalid or cycling S3 pagination")
            pagination_tokens.add(continuation)
        if assert_freeze is not None:
            assert_freeze()
        rows.sort(key=lambda x: x["key"])
        manifest = {"format": fmt, "objects": rows, "total_bytes": total}
        path = root / MANIFEST
        with path.open("x", encoding="utf-8") as fp:
            json.dump(manifest, fp, sort_keys=True, indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        os.chmod(path, 0o600)
        if verify_source_after:
            # Detect a source that mutated while the export was being built.
            # The unfinished marker is intentionally excluded from verification
            # until the remote consistency check has completed.
            incomplete.unlink()
            try:
                verify_source_s3(client, bucket, root, max_objects=max_objects, assert_freeze=assert_freeze)
                if assert_freeze is not None:
                    assert_freeze()
            except Exception:
                incomplete.write_text("Source changed during export\n", encoding="utf-8")
                os.chmod(incomplete, 0o600)
                raise
        else:
            if assert_freeze is not None:
                assert_freeze()
            incomplete.unlink()
        dirfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
        return manifest
    except Exception:
        # Do not delete caller-provided directories or pre-existing data on failure.
        raise


def verify_export(destination):
    root = Path(destination)
    if not root.is_dir() or root.is_symlink():
        raise RecoveryError("Invalid export root")
    if (root / ".INCOMPLETE").exists() or (root / ".INCOMPLETE").is_symlink():
        raise RecoveryError("Incomplete or failed S3 export")
    mp = root / MANIFEST
    if mp.is_symlink() or not mp.is_file():
        raise RecoveryError("Missing manifest")
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    fmt = manifest.get("format")
    if fmt not in (FULL_FORMAT, LEGACY_FORMAT):
        raise RecoveryError("Invalid export format")
    rows = manifest.get("objects")
    if not isinstance(rows, list):
        raise RecoveryError("Invalid object inventory")
    seen = set()
    total = 0
    for entry in rows:
        if not isinstance(entry, dict):
            raise RecoveryError("Invalid object entry")
        key = entry.get("key")
        digest = entry.get("sha256")
        size = entry.get("size")
        if (
            not isinstance(key, str)
            or not _valid_key(key, fmt)
            or key in seen
            or any(other.startswith(key + "/") or key.startswith(other + "/") for other in seen)
            or (fmt == LEGACY_FORMAT and digest != key.split("/")[-1])
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or type(size) is not int
            or size < 0
        ):
            raise RecoveryError("Invalid object inventory entry")
        seen.add(key)
        path = root.joinpath(*key.split("/"))
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size or _hash_file(path) != digest:
            raise RecoveryError("Corrupted or missing artifact")
        total += size
    if manifest.get("total_bytes") != total:
        raise RecoveryError("Inventory total mismatch")
    actual = set()
    for base, dirs, files in os.walk(root, followlinks=False):
        for d in dirs:
            if (Path(base) / d).is_symlink():
                raise RecoveryError("Unexpected symlink")
        for name in files:
            path = Path(base) / name
            if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
                raise RecoveryError("Unexpected entry")
            rel = path.relative_to(root).as_posix()
            if rel != MANIFEST:
                actual.add(rel)
    if actual != seen:
        raise RecoveryError("Extra or missing objects")
    return {"objects": len(rows), "total_bytes": total}


def verify_source_s3(client, bucket, source, *, max_objects=100000, assert_freeze=None):
    """Read-only revalidation of an export against its source bucket.

    Detects added/deleted objects and byte-level mutations, not merely S3 ETags.
    Requires writers to remain quiesced through the check; neither listing nor
    object reads alone creates an atomic S3 snapshot.
    """
    root = Path(source)
    local = verify_export(root)
    if local["objects"] > max_objects:
        raise RecoveryError("Object count limit exceeded")
    fmt = _inventory_format(root)
    inventory = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["objects"]
    expected = {entry["key"]: entry for entry in inventory}
    discovered = set()
    continuation = None
    pages = set()
    while True:
        if assert_freeze is not None:
            assert_freeze()
        params = {"Bucket": bucket, "Prefix": _inventory_prefix(fmt), "MaxKeys": 1000}
        if continuation:
            params["ContinuationToken"] = continuation
        response = client.list_objects_v2(**params)
        for item in response.get("Contents", []):
            if assert_freeze is not None:
                assert_freeze()
            key = item.get("Key")
            if not isinstance(key, str) or not _valid_key(key, fmt) or key in discovered:
                raise RecoveryError("Unsafe or duplicated source key")
            discovered.add(key)
            if len(discovered) > max_objects:
                raise RecoveryError("Object count limit exceeded")
            if key not in expected or item.get("Size") != expected[key]["size"]:
                raise RecoveryError("Source inventory differs from offline export")
            _verify_remote_object(client, bucket, expected[key], assert_freeze=assert_freeze)
        if not response.get("IsTruncated"):
            break
        token = response.get("NextContinuationToken")
        if not token or token in pages:
            raise RecoveryError("S3 listing pagination failed to advance")
        pages.add(token)
        continuation = token
    if discovered != set(expected):
        raise RecoveryError("Source inventory differs from offline export")
    return {"verified": len(discovered), "total_bytes": local["total_bytes"], "complete": True}


class _StreamingDigestWriter:
    """Hash S3 bytes while receiving them without staging whole objects on disk."""

    def __init__(self, expected, assert_freeze=None):
        self.assert_freeze = assert_freeze
        if type(expected) is not int or expected < 0:
            raise RecoveryError("Invalid S3 object length")
        self.expected = expected
        self.received = 0
        self.digest = hashlib.sha256()

    def write(self, data):
        if self.assert_freeze is not None:
            self.assert_freeze()
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise RecoveryError("Invalid remote S3 byte stream")
        if self.received + len(data) > self.expected:
            raise RecoveryError("S3 download exceeded declared object size")
        self.digest.update(data)
        self.received += len(data)
        return len(data)

    def flush(self):
        pass


def _verify_remote_object(client, bucket, entry, *, assert_freeze=None):
    """Verify size and SHA-256 without writing the remote object to temporary disk."""
    receiver = _StreamingDigestWriter(entry["size"], assert_freeze=assert_freeze)
    client.download_fileobj(bucket, entry["key"], receiver)
    if assert_freeze is not None:
        assert_freeze()
    if receiver.received != receiver.expected:
        raise RecoveryError("Remote S3 object size differs from verified inventory")
    if receiver.digest.hexdigest() != entry["sha256"]:
        raise RecoveryError("Destination S3 object differs from verified inventory")


def _object_exists(client, bucket, key):
    try:
        client.head_object(Bucket=bucket, Key=key)
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        if str(code) in ("404", "NoSuchKey", "NotFound"):
            return False
        raise RecoveryError("Cannot establish whether destination object exists") from exc
    return True


def verify_target_s3(client, bucket, source, *, strict=False, max_objects=100000):
    """Read-only comparison of target objects with a verified local export."""
    root = Path(source)
    verify_export(root)
    fmt = _inventory_format(root)
    rows = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["objects"]
    verified = 0
    missing = 0
    for entry in rows:
        if _object_exists(client, bucket, entry["key"]):
            _verify_remote_object(client, bucket, entry)
            verified += 1
        else:
            missing += 1
    unexpected = 0
    if strict:
        expected = {entry["key"] for entry in rows}
        discovered = set()
        continuation = None
        tokens = set()
        while True:
            params = {"Bucket": bucket, "Prefix": _inventory_prefix(fmt), "MaxKeys": 1000}
            if continuation:
                params["ContinuationToken"] = continuation
            response = client.list_objects_v2(**params)
            for item in response.get("Contents", []):
                key = item.get("Key")
                if not isinstance(key, str) or not _valid_key(key, fmt) or key in discovered:
                    raise RecoveryError("Invalid or duplicated destination object key")
                discovered.add(key)
                if len(discovered) > max_objects:
                    raise RecoveryError("Destination inventory exceeds object limit")
            if not response.get("IsTruncated"):
                break
            token = response.get("NextContinuationToken")
            if not token or token in tokens:
                raise RecoveryError("Invalid destination pagination")
            tokens.add(token)
            continuation = token
        unexpected = len(discovered - expected)
        if discovered != expected:
            missing = max(missing, len(expected - discovered))
    result = {"verified": verified, "missing": missing, "complete": missing == 0 and unexpected == 0}
    if strict:
        result["unexpected"] = unexpected
    return result


def reconcile_s3(source_client, source_bucket, target_client, target_bucket, export_root, *, max_objects=100000):
    """Verify an offline export against BOTH remote buckets without modifying either.

    Source must be quiesced for a meaningful consistent comparison. Fail closed
    if the source diverges or the target has missing, additional or corrupt data.
    """
    if not source_bucket or not target_bucket or source_bucket == target_bucket and source_client is target_client:
        raise RecoveryError("Source and target must be distinct buckets or clients")
    source = verify_source_s3(source_client, source_bucket, export_root, max_objects=max_objects)
    target = verify_target_s3(target_client, target_bucket, export_root, strict=True, max_objects=max_objects)
    report = {
        "format": "packsphere-s3-reconciliation-v1",
        "source": source,
        "target": target,
        "complete": source["complete"] is True and target["complete"] is True,
    }
    return report


def restore_s3(client, bucket, source, *, max_objects=100000, resume=False):
    """Restore without overwriting existing S3 keys, including concurrent writers.

    Uses conditional PutObject IfNoneMatch=* as the atomic publication gate.
    Resume accepts existing objects ONLY after verifying their actual bytes.
    Source must be quiesced by the operator for a coherent DB/storage recovery.
    """
    root = Path(source)
    result = verify_export(root)
    if result["objects"] > max_objects:
        raise RecoveryError("Object count limit exceeded")
    rows = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["objects"]
    # Preflight the entire destination before performing any write.
    existing = set()
    for entry in rows:
        if _object_exists(client, bucket, entry["key"]):
            if not resume:
                raise RecoveryError("Destination object already exists (use --resume to verify existing objects)")
            _verify_remote_object(client, bucket, entry)
            existing.add(entry["key"])
    uploaded = 0
    for entry in rows:
        if entry["key"] in existing:
            # Recheck to detect mutation between preflight and completion.
            _verify_remote_object(client, bucket, entry)
            continue
        path = root.joinpath(*entry["key"].split("/"))
        if path.is_symlink() or path.stat().st_size != entry["size"] or _hash_file(path) != entry["sha256"]:
            raise RecoveryError("Source changed during restore")
        try:
            with path.open("rb") as inp:
                # upload_fileobj does not support IfNoneMatch: use put_object.
                client.put_object(
                    Bucket=bucket,
                    Key=entry["key"],
                    Body=inp,
                    ContentLength=entry["size"],
                    IfNoneMatch="*",
                    Metadata={"sha256": entry["sha256"]},
                )
        except Exception as exc:
            code = str(getattr(exc, "response", {}).get("Error", {}).get("Code"))
            if code in ("PreconditionFailed", "412", "ConditionalRequestConflict", "409"):
                raise RecoveryError("Concurrent S3 writer prevented conditional restore") from exc
            raise
        _verify_remote_object(client, bucket, entry)
        uploaded += 1
    return {"objects": uploaded, "reused": len(existing), "total_bytes": result["total_bytes"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline S3 tenant blob recovery inventory")
    sub = parser.add_subparsers(dest="action", required=True)
    e = sub.add_parser("export")
    e.add_argument("bucket")
    e.add_argument("destination")
    e.add_argument("--endpoint-url")
    e.add_argument("--max-bytes", type=int, default=100 * 1024**3)
    e.add_argument(
        "--all-namespaces",
        action="store_true",
        help="Export every S3 object, not only tenant blobs; requires writes to be quiesced",
    )
    e.add_argument(
        "--verify-source-after",
        action="store_true",
        help="Read back every remote object and compare the complete source inventory",
    )
    v = sub.add_parser("verify")
    v.add_argument("destination")
    r = sub.add_parser("restore")
    r.add_argument("bucket")
    r.add_argument("source")
    r.add_argument("--endpoint-url")
    r.add_argument("--resume", action="store_true")
    t = sub.add_parser("verify-target")
    t.add_argument("bucket")
    t.add_argument("source")
    t.add_argument("--endpoint-url")
    t.add_argument("--strict", action="store_true")
    vs = sub.add_parser("verify-source")
    vs.add_argument("bucket")
    vs.add_argument("source")
    vs.add_argument("--endpoint-url")
    rc = sub.add_parser("reconcile", help="Read-only byte-level source/export/target comparison")
    rc.add_argument("source_bucket")
    rc.add_argument("target_bucket")
    rc.add_argument("export")
    rc.add_argument("--source-endpoint-url")
    rc.add_argument("--target-endpoint-url")
    rc.add_argument("--max-objects", type=int, default=100000)
    args = parser.parse_args(argv)
    if args.action == "export":
        import boto3

        report = export_s3(
            boto3.client("s3", endpoint_url=args.endpoint_url),
            args.bucket,
            args.destination,
            max_bytes=args.max_bytes,
            verify_source_after=args.verify_source_after,
            all_namespaces=args.all_namespaces,
        )
        print(json.dumps({"objects": len(report["objects"]), "total_bytes": report["total_bytes"]}))
    elif args.action == "restore":
        import boto3

        print(
            json.dumps(
                restore_s3(
                    boto3.client("s3", endpoint_url=args.endpoint_url), args.bucket, args.source, resume=args.resume
                )
            )
        )
    elif args.action == "verify-source":
        import boto3

        print(
            json.dumps(verify_source_s3(boto3.client("s3", endpoint_url=args.endpoint_url), args.bucket, args.source))
        )
    elif args.action == "reconcile":
        import boto3

        report = reconcile_s3(
            boto3.client("s3", endpoint_url=args.source_endpoint_url),
            args.source_bucket,
            boto3.client("s3", endpoint_url=args.target_endpoint_url),
            args.target_bucket,
            args.export,
            max_objects=args.max_objects,
        )
        print(json.dumps(report, sort_keys=True))
        if not report["complete"]:
            raise SystemExit(1)
    elif args.action == "verify-target":
        import boto3

        report = verify_target_s3(
            boto3.client("s3", endpoint_url=args.endpoint_url), args.bucket, args.source, strict=args.strict
        )
        print(json.dumps(report))
        if not report["complete"]:
            raise SystemExit(1)
    else:
        print(json.dumps(verify_export(args.destination)))


if __name__ == "__main__":
    main()
