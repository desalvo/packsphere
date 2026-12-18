"""Conservative offline S3 bucket configuration export and explicit restore.

Never stores bucket credentials, never modifies a bucket during export/verify.
Unsupported provider operations fail closed instead of silently omitting state.
"""

from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

FORMAT = "packsphere-s3-bucket-configuration-v1"
CONFIG_FILE = "BUCKET-CONFIG.json"
# Only provider settings with a documented reversible delete API can be
# restored to an attested absent state. Versioning and Object Lock are NOT
# reversible and must always fail closed when incompatible.
DELETE_OPERATIONS = {
    "policy": "delete_bucket_policy",
    "lifecycle": "delete_bucket_lifecycle",
    "encryption": "delete_bucket_encryption",
    "public_access_block": "delete_public_access_block",
    "ownership_controls": "delete_bucket_ownership_controls",
}

OPERATIONS = (
    ("policy", "get_bucket_policy", "put_bucket_policy", "Policy"),
    ("versioning", "get_bucket_versioning", "put_bucket_versioning", "VersioningConfiguration"),
    ("lifecycle", "get_bucket_lifecycle_configuration", "put_bucket_lifecycle_configuration", "LifecycleConfiguration"),
    ("encryption", "get_bucket_encryption", "put_bucket_encryption", "ServerSideEncryptionConfiguration"),
    ("public_access_block", "get_public_access_block", "put_public_access_block", "PublicAccessBlockConfiguration"),
    ("ownership_controls", "get_bucket_ownership_controls", "put_bucket_ownership_controls", "OwnershipControls"),
)


class BucketConfigurationError(ValueError):
    pass


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _absent(error):
    response = getattr(error, "response", None)
    code = (response or {}).get("Error", {}).get("Code")
    return str(code) in {
        "NoSuchBucketPolicy",
        "NoSuchLifecycleConfiguration",
        "ServerSideEncryptionConfigurationNotFoundError",
        "NoSuchPublicAccessBlockConfiguration",
        "OwnershipControlsNotFoundError",
    }


def _sanitise(response, name):
    if name == "policy":
        value = response["Policy"]
        if not isinstance(value, str):
            raise BucketConfigurationError("Invalid bucket policy")
        return json.loads(value)
    if name == "versioning":
        return {k: response[k] for k in ("Status", "MFADelete") if k in response}
    key = dict((n, p) for n, _, _, p in OPERATIONS)[name]
    value = response[key]
    # Reject non-JSON content instead of exporting opaque objects or credentials.
    _canonical(value)
    return value


def capture(client, bucket, destination, *, assert_freeze=None):
    """Require all supported configuration reads; write atomically, mode 0600."""
    destination = Path(destination)
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise BucketConfigurationError("Destination must not exist and parent must exist")
    if not isinstance(bucket, str) or not bucket.strip():
        raise BucketConfigurationError("Invalid bucket")
    state = {}
    for name, getter, _, _ in OPERATIONS:
        if assert_freeze is not None:
            assert_freeze()
        try:
            value = _sanitise(getattr(client, getter)(Bucket=bucket), name)
            state[name] = (
                {"present": False} if name == "versioning" and not value else {"present": True, "value": value}
            )
        except Exception as exc:
            if _absent(exc):
                state[name] = {"present": False}
            else:
                raise BucketConfigurationError("Cannot capture " + name) from exc
    if assert_freeze is not None:
        assert_freeze()
    payload = {"format": FORMAT, "bucket": bucket, "configuration": state}
    payload["sha256"] = hashlib.sha256(_canonical(payload)).hexdigest()
    raw = _canonical(payload) + b"\n"
    if len(raw) > 1024 * 1024:
        raise BucketConfigurationError("Configuration too large")
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        parent_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return payload


def verify(source):
    source = Path(source)
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 1024 * 1024:
        raise BucketConfigurationError("Invalid configuration artifact")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
        if set(data) != {"format", "bucket", "configuration", "sha256"} or data["format"] != FORMAT:
            raise BucketConfigurationError("Unsupported configuration format")
        if not isinstance(data["bucket"], str) or not data["bucket"].strip():
            raise BucketConfigurationError("Invalid bucket name")
        conf = data["configuration"]
        if not isinstance(conf, dict) or set(conf) != {x[0] for x in OPERATIONS}:
            raise BucketConfigurationError("Incomplete bucket configuration")
        for name, entry in conf.items():
            if not isinstance(entry, dict) or type(entry.get("present")) is not bool:
                raise BucketConfigurationError("Invalid configuration entry")
            if set(entry) != ({"present", "value"} if entry["present"] else {"present"}):
                raise BucketConfigurationError("Invalid configuration entry")
            if entry["present"] and name == "policy" and not isinstance(entry["value"], dict):
                raise BucketConfigurationError("Invalid policy")
        expected = hashlib.sha256(_canonical({k: v for k, v in data.items() if k != "sha256"})).hexdigest()
        if data["sha256"] != expected:
            raise BucketConfigurationError("Configuration checksum mismatch")
        return data
    except (ValueError, KeyError, TypeError, UnicodeError) as exc:
        raise BucketConfigurationError("Invalid configuration artifact") from exc


def compare_remote(client, bucket, source):
    """Read-only, exact comparison with an attested configuration artifact.

    Every supported property must be independently readable. Missing values are
    distinguished from inaccessible values, and absent settings must be absent.
    """
    data = verify(source)
    if bucket != data["bucket"]:
        raise BucketConfigurationError("Bucket identity mismatch")
    mismatch = []
    for name, getter, _, _ in OPERATIONS:
        expected = data["configuration"][name]
        try:
            actual = {"present": True, "value": _sanitise(getattr(client, getter)(Bucket=bucket), name)}
            if name == "versioning" and not actual["value"]:
                actual = {"present": False}
        except Exception as exc:
            if _absent(exc):
                actual = {"present": False}
            else:
                raise BucketConfigurationError("Cannot inspect remote " + name) from exc
        if actual != expected:
            mismatch.append(name)
    return {"complete": not mismatch, "mismatches": mismatch, "verified_properties": len(OPERATIONS)}


def restore(client, bucket, source, *, apply=False, allow_delete_absent=False):
    """Preview by default; explicit apply only for an empty/new configuration target.

    This deliberately does not delete existing bucket settings for absent sources,
    nor overwrite a different bucket without an explicit external migration step.
    """
    data = verify(source)
    if bucket != data["bucket"]:
        raise BucketConfigurationError("Bucket identity mismatch")
    present = [name for name, _, _, _ in OPERATIONS if data["configuration"][name]["present"]]
    absent = [name for name, _, _, _ in OPERATIONS if not data["configuration"][name]["present"]]
    if not apply:
        return {"dry_run": True, "would_apply": present, "absent_not_deleted": absent}
    if absent and not allow_delete_absent:
        raise BucketConfigurationError("Refusing non-exact restore: absent settings require manual handling")
    # A partially applied restore is NOT atomic. Fail before writes if the target
    # cannot be inspected completely, and refuse to overwrite pre-existing settings.
    to_delete = []
    for name, getter, _, _ in OPERATIONS:
        try:
            current = _sanitise(getattr(client, getter)(Bucket=bucket), name)
        except Exception as exc:
            if _absent(exc):
                continue
            raise BucketConfigurationError("Cannot preflight target " + name) from exc
        if name == "versioning" and not current:
            continue
        if name in absent and allow_delete_absent:
            if name not in DELETE_OPERATIONS:
                raise BucketConfigurationError("Non-reversible bucket setting cannot be deleted safely")
            to_delete.append(name)
            continue
        raise BucketConfigurationError("Target already configures " + name)
    for name, _, setter, key in OPERATIONS:
        if name in absent:
            continue
        value = data["configuration"][name]["value"]
        if name == "policy":
            kwargs = {"Policy": json.dumps(value, sort_keys=True)}
        elif name == "versioning":
            kwargs = {"VersioningConfiguration": value}
        else:
            kwargs = {key: value}
        try:
            getattr(client, setter)(Bucket=bucket, **kwargs)
        except Exception as exc:
            raise BucketConfigurationError("Partial restore; operator reconciliation required at " + name) from exc
    # Deletes are opt-in because they are destructive. Execute only after the
    # entire target has been preflighted, never silently ignore a failure.
    for name in to_delete:
        try:
            getattr(client, DELETE_OPERATIONS[name])(Bucket=bucket)
        except Exception as exc:
            raise BucketConfigurationError("Partial restore; operator reconciliation required at " + name) from exc
    return {
        "dry_run": False,
        "applied": present,
        "deleted_absent": to_delete,
        "requires_post_restore_verification": True,
    }
