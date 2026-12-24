"""Operator-configured remote OCI replication, gated by native registry admission.

A private JSON definition under storage_root/oci-replicas/<name>.json holds no inline
secrets. Queued jobs carry a name only; the worker resolves configuration at runtime.
"""

from __future__ import annotations
import json
import hashlib
import os
import stat
from pathlib import Path
import re
import shutil
import tempfile
from .oci_remote_pull import pull_registry, _safe_base, _safe_repo, _safe_reference
from .oci_mirror_import import import_layout, _NAME, validate_layer_limit, DEFAULT_LAYER_BYTES
from .oci_bearer import validate_auth

_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")
_KEYS = {
    "source_registry",
    "source_repository",
    "source_reference",
    "source_token_file",
    "source_bearer_realm",
    "source_bearer_service",
    "source_basic_file",
    "max_layer_bytes",
    "destination_registry",
    "destination_tenant",
    "destination_project",
    "destination_tag",
    "destination_token_file",
    "max_bytes",
    "interval_seconds",
}


class ReplicaError(ValueError):
    pass


def validate_definition(data):
    if not isinstance(data, dict) or set(data) - _KEYS:
        raise ReplicaError("Unrecognized or inline secret field")
    try:
        _safe_base(data["source_registry"])
        _safe_repo(data["source_repository"])
        _safe_reference(data["source_reference"])
        _safe_base(data["destination_registry"])
        if not _NAME.fullmatch(data["destination_tenant"]) or not _NAME.fullmatch(data["destination_project"]):
            raise ReplicaError("Invalid destination name")
        _safe_reference(data.get("destination_tag", "latest"))
        try:
            validate_layer_limit(data.get("max_layer_bytes", DEFAULT_LAYER_BYTES))
            validate_auth(
                data.get("source_token_file"),
                data.get("source_bearer_realm"),
                data.get("source_bearer_service"),
                data.get("source_basic_file"),
            )
        except ValueError as error:
            raise ReplicaError(str(error)) from error
        secrets = ["destination_token_file"]
        if data.get("source_bearer_realm") is None:
            secrets.append("source_token_file")
        elif data.get("source_basic_file") is not None:
            secrets.append("source_basic_file")
        for key in secrets:
            p = Path(data[key])
            if not p.is_absolute() or p.is_symlink() or not p.is_file() or p.stat().st_mode & 0o077:
                raise ReplicaError("Token file must be a restricted absolute regular file")
        interval = data.get("interval_seconds")
        if interval is not None and (type(interval) is not int or not 300 <= interval <= 2592000):
            raise ReplicaError("Invalid interval_seconds")
        maximum = data.get("max_bytes", 20 * 1024**3)
        if type(maximum) is not int or not 1 <= maximum <= 200 * 1024**3:
            raise ReplicaError("Invalid max_bytes")
    except (KeyError, TypeError, AttributeError) as e:
        raise ReplicaError("Incomplete OCI replica definition") from e
    return data


_MAX_DEFINITION_BYTES = 64 * 1024


def load_definition(root, name):
    """Read a bounded, private definition through pinned, no-follow descriptors.

    The directory and file are both opened without following symlinks. Their
    identity and metadata are verified after reading to reject concurrent
    replacement or in-place modification of the config.
    """
    if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
        raise ReplicaError("Invalid replica name")
    parent = Path(root) / "oci-replicas"
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = None
    file_fd = None
    try:
        directory_fd = os.open(parent, flags | getattr(os, "O_DIRECTORY", 0))
        parent_before = os.fstat(directory_fd)
        if not stat.S_ISDIR(parent_before.st_mode):
            raise ReplicaError("Unsafe replica configuration directory")
        file_fd = os.open(name + ".json", flags, dir_fd=directory_fd)
        before = os.fstat(file_fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_mode & 0o077
            or before.st_size > _MAX_DEFINITION_BYTES
        ):
            raise ReplicaError("Missing or unsafe replica configuration")
        data = bytearray()
        while len(data) <= _MAX_DEFINITION_BYTES:
            chunk = os.read(file_fd, min(8192, _MAX_DEFINITION_BYTES + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        after = os.fstat(file_fd)
        parent_after = os.fstat(directory_fd)
        if (
            len(data) > _MAX_DEFINITION_BYTES
            or len(data) != before.st_size
            or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_nlink)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_nlink)
            or (parent_before.st_dev, parent_before.st_ino) != (parent_after.st_dev, parent_after.st_ino)
            or os.stat(name + ".json", dir_fd=directory_fd, follow_symlinks=False).st_ino != before.st_ino
            or os.stat(parent, follow_symlinks=False).st_ino != parent_before.st_ino
        ):
            raise ReplicaError("Replica configuration changed during read")
        return validate_definition(json.loads(data.decode("utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReplicaError("Missing or unsafe replica configuration") from exc
    finally:
        if file_fd is not None:
            os.close(file_fd)
        if directory_fd is not None:
            os.close(directory_fd)


def definition_digest(config):
    """Canonical identity of the validated, secret-free replica definition."""
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def replicate(
    root,
    name,
    *,
    dry_run=False,
    report=None,
    publication_guard=None,
    expected_definition_digest=None,
    fencing_engine=None,
    fencing_resource=None,
):
    """Replicate while holding a shared DR writer fence across remote publication.

    When enabled, fencing encloses the complete job, including remote transfer,
    rather than just the last manifest update. The remote registry must also
    participate in the same DR protocol for end-to-end capture guarantees.
    """
    if (fencing_engine is None) != (fencing_resource is None):
        raise ReplicaError("Recovery writer fencing requires both engine and resource")
    if fencing_engine is None or dry_run:
        return _replicate_unfenced(
            root,
            name,
            dry_run=dry_run,
            report=report,
            publication_guard=publication_guard,
            expected_definition_digest=expected_definition_digest,
        )
    from .writer_fencing import coordinated_writer_lock

    with coordinated_writer_lock(fencing_engine, fencing_resource) as assert_fence:
        assert_fence()

        def fenced_publication_guard():
            assert_fence()
            if publication_guard is not None:
                publication_guard()
            assert_fence()

        result = _replicate_unfenced(
            root,
            name,
            dry_run=False,
            report=report,
            publication_guard=fenced_publication_guard,
            expected_definition_digest=expected_definition_digest,
        )
        assert_fence()
        return result


def _replicate_unfenced(
    root, name, *, dry_run=False, report=None, publication_guard=None, expected_definition_digest=None
):
    config = load_definition(root, name)
    if expected_definition_digest is not None:
        if (
            not isinstance(expected_definition_digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_definition_digest)
            or definition_digest(config) != expected_definition_digest
        ):
            raise ReplicaError("OCI replica definition changed since scheduling")
    if report:
        report({"event": "validating"})

    # A queued job's definition is rechecked before publication; the configuration
    # may have changed while downloading a potentially large remote image.
    def verify_scheduled_definition():
        if expected_definition_digest is not None:
            current = load_definition(root, name)
            if definition_digest(current) != expected_definition_digest:
                raise ReplicaError("OCI replica definition changed since scheduling")

    # Dry run validates the configuration without accessing or modifying a remote registry.
    if dry_run:
        return {"name": name, "dry_run": True}
    parent = Path(root) / "oci-replica-staging"
    parent.mkdir(parents=True, exist_ok=True)
    if parent.is_symlink():
        raise ReplicaError("Unsafe staging directory")
    work = Path(tempfile.mkdtemp(prefix=".oci-replica-", dir=parent))
    try:
        if report:
            report({"event": "pulling"})
        fetched = pull_registry(
            config["source_registry"],
            config["source_repository"],
            config["source_reference"],
            work / "layout",
            token_file=config.get("source_token_file"),
            **{
                key: config["source_" + key]
                for key in ("bearer_realm", "bearer_service", "basic_file")
                if "source_" + key in config
            },
            **{key: config[key] for key in ("max_layer_bytes",) if key in config},
            max_bytes=config.get("max_bytes", 20 * 1024**3),
        )
        if report:
            report({"event": "importing", "bytes_downloaded": fetched["bytes_downloaded"]})
        # Validate the PostgreSQL advisory lock and queue lease immediately
        # before publishing remotely. A stale worker must not begin import.
        verify_scheduled_definition()
        if publication_guard is not None:
            publication_guard()
        result = import_layout(
            work / "layout",
            config["destination_registry"],
            config["destination_tenant"],
            config["destination_project"],
            tag=config.get("destination_tag", "latest"),
            token_file=config["destination_token_file"],
            **{key: config[key] for key in ("max_layer_bytes",) if key in config},
        )
        # The remote operation may already be visible; losing ownership here
        # must fail the job as uncertain rather than claim success.
        if publication_guard is not None:
            publication_guard()
        if report:
            report({"event": "published", "bytes_downloaded": fetched["bytes_downloaded"]})
        return {
            "name": name,
            "dry_run": False,
            "bytes_downloaded": fetched["bytes_downloaded"],
            "manifests": result["manifests"],
            "blobs": result["blobs"],
        }
    finally:
        shutil.rmtree(work)
