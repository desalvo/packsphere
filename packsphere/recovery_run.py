"""Conservative, offline, staged recovery of an attested PackSphere set.

Not atomic across S3 and POSIX. Stages locally before any remote writes;
optionally imports PostgreSQL into a separate empty database; never decrypts secrets or activates a server.
"""

from __future__ import annotations
import argparse
import fcntl
import json
import hashlib
import os
import stat
import tempfile
from pathlib import Path

from . import recovery_set, offline_bundle, s3_recovery, s3_bucket_configuration


CHECKPOINT = ".packsphere-recovery-checkpoint.json"


def _files_inventory(root):
    """Hash staged regular files through pinned no-follow descriptors.

    Detect mutation during reads, inode substitution and hardlinked payloads.
    This is a local tamper check, not distributed writer fencing.
    """
    rows = {}
    for base, directories, files in os.walk(root, followlinks=False):
        for dirname in directories:
            path = Path(base) / dirname
            if path.is_symlink() or not path.is_dir():
                raise ValueError("Unsafe staged directory")
        for filename in files:
            path = Path(base) / filename
            if filename == CHECKPOINT and path.parent == root:
                continue
            fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
            try:
                before = os.fstat(fd)
                if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                    raise ValueError("Unsafe staged file")
                digest = hashlib.sha256()
                size = 0
                while True:
                    block = os.read(fd, 1024 * 1024)
                    if not block:
                        break
                    size += len(block)
                    digest.update(block)
                after = os.fstat(fd)
                path_info = path.lstat()

                def identity(x):
                    return (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)

                if (
                    identity(before) != identity(after)
                    or identity(after) != identity(path_info)
                    or size != before.st_size
                    or after.st_nlink != 1
                    or not stat.S_ISREG(path_info.st_mode)
                ):
                    raise ValueError("Staged file changed during inventory")
                relative = path.relative_to(root).as_posix()
                rows[relative] = {"size": size, "sha256": digest.hexdigest()}
            finally:
                os.close(fd)
    return rows


def _save_checkpoint(root, certified, *, postgres_imported):
    # This binds the staged content to a verified source set. It does NOT
    # guarantee PostgreSQL's external state or S3's atomicity.
    record = {
        "format": "packsphere-recovery-stage-v1",
        "bundle_sha256": certified["bundle_sha256"],
        "s3_objects": certified["s3_objects"],
        "database_imported": bool(postgres_imported),
        "bucket_configuration": certified.get("bucket_configuration"),
        "files": _files_inventory(root),
    }
    payload = (json.dumps(record, sort_keys=True) + "\n").encode()
    temporary = None
    published_identity = None
    checkpoint = root / CHECKPOINT
    try:
        fd, temporary = tempfile.mkstemp(prefix=".recovery-", dir=root)
        with os.fdopen(fd, "wb") as out:
            os.fchmod(out.fileno(), 0o600)
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
            info = os.fstat(out.fileno())
            published_identity = (info.st_dev, info.st_ino)
        os.link(temporary, checkpoint, follow_symlinks=False)
        folder = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(folder)
        except OSError:
            # A checkpoint without a durable directory entry must not be
            # accepted as a successfully staged recovery. Never remove a
            # different file substituted by a concurrent actor.
            try:
                current = checkpoint.lstat()
                if not stat.S_ISLNK(current.st_mode) and (current.st_dev, current.st_ino) == published_identity:
                    checkpoint.unlink()
                    try:
                        os.fsync(folder)
                    except OSError:
                        pass  # Filesystem durability is no longer provable.
            except FileNotFoundError:
                pass
            raise
        finally:
            os.close(folder)
    finally:
        if temporary:
            Path(temporary).unlink(missing_ok=True)


def _verify_checkpoint(root, certified):
    checkpoint = root / CHECKPOINT
    # Open without following a symlink and validate the *opened inode*. A path
    # stat followed by read_text would permit substitution between the calls.
    try:
        fd = os.open(checkpoint, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise ValueError("Missing or unsafe recovery checkpoint") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= 1048576:
            raise ValueError("Missing or unsafe recovery checkpoint")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            payload = stream.read(1048577)
        after = os.fstat(fd)
        path_info = checkpoint.lstat()

        def identity(item):
            return (
                item.st_dev,
                item.st_ino,
                item.st_size,
                item.st_mtime_ns,
                item.st_ctime_ns,
                item.st_nlink,
            )

        if (
            len(payload) != info.st_size
            or identity(info) != identity(after)
            or identity(after) != identity(path_info)
            or not stat.S_ISREG(path_info.st_mode)
        ):
            raise ValueError("Recovery checkpoint changed during read")
        record = json.loads(payload.decode("utf-8"))
    finally:
        os.close(fd)
    if (
        not isinstance(record, dict)
        or record.get("format") != "packsphere-recovery-stage-v1"
        or record.get("bundle_sha256") != certified["bundle_sha256"]
        or record.get("s3_objects") != certified["s3_objects"]
        or record.get("bucket_configuration") != certified.get("bucket_configuration")
        or set(record)
        != {"format", "bundle_sha256", "s3_objects", "database_imported", "bucket_configuration", "files"}
        or not isinstance(record.get("files"), dict)
        or type(record.get("database_imported")) is not bool
        or record["files"] != _files_inventory(root)
    ):
        raise ValueError("Staged recovery content does not match its checkpoint")
    from .offline_bundle import inspect_staged_restore

    inspect_staged_restore(root)
    return record


def _stage_unlocked(
    attestation,
    bundle,
    s3_export,
    destination,
    *,
    client=None,
    bucket=None,
    resume=False,
    strict=True,
    postgres_destination=None,
    postgres_source=None,
    bucket_configuration=None,
    apply_bucket_configuration=False,
    delete_absent_bucket_configuration=False,
    hmac_key_file=None,
    require_authentication=False,
):
    """Validate all sources, optionally preflight S3, then stage and restore.

    The caller must keep all writers stopped until database, storage and
    credentials are validated and switched over by an operator.
    """
    dst = Path(destination).absolute()
    if dst.is_symlink() or (dst.exists() and not resume):
        raise FileExistsError("Local recovery destination must be new unless explicitly resuming")
    if resume and not dst.is_dir():
        raise ValueError("Resuming requires a previously staged real directory")
    if not dst.parent.is_dir() or dst.parent.is_symlink():
        raise ValueError("Recovery destination parent must be a real directory")
    if delete_absent_bucket_configuration and not apply_bucket_configuration:
        raise ValueError("Deleting absent bucket settings requires explicit configuration apply")
    if apply_bucket_configuration and (client is None or not bucket_configuration):
        raise ValueError("Applying S3 bucket configuration requires a client and attested configuration")
    if (client is None) != (bucket is None):
        raise ValueError("S3 client and bucket must be supplied together")
    if bool(postgres_destination) != bool(postgres_source):
        raise ValueError("Both PostgreSQL source and destination URLs are required")
    verified = recovery_set.verify(
        attestation,
        bundle,
        s3_export,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    remote = None
    if client is not None:
        remote = recovery_set.preflight(
            attestation,
            bundle,
            s3_export,
            client,
            bucket,
            strict=strict,
            bucket_configuration=bucket_configuration,
            hmac_key_file=hmac_key_file,
            require_authentication=require_authentication,
        )
        if remote["destination_state"] == "partial" and not resume:
            raise ValueError("Partial remote destination requires explicit --resume")
        if remote["destination_state"] == "complete" and not resume:
            raise ValueError("Already restored S3 destination requires explicit --resume")
    if resume:
        checkpoint = _verify_checkpoint(dst, verified)
        # Database imports are deliberately never repeated automatically.
        if postgres_destination and not checkpoint["database_imported"]:
            raise ValueError("Cannot automatically resume an unfinished PostgreSQL import")
        local = {
            "destination": str(dst),
            "staged": True,
            "database_imported": checkpoint["database_imported"],
            "resumed": True,
        }
    else:
        if postgres_destination:
            local = offline_bundle.restore_postgres_bundle(
                bundle, dst, postgres_destination, source_url=postgres_source
            )
        else:
            local = offline_bundle.restore(bundle, dst)
        _save_checkpoint(dst, verified, postgres_imported=local.get("database_imported", False))
    result = {
        "verified": True,
        "local": local,
        "source_objects": verified["s3_objects"],
        "database_imported": bool(local.get("database_imported", False)),
        "secrets_activated": False,
        "activation_required": True,
        "s3": None,
        "bucket_configuration_verified": verified.get("bucket_configuration") is not None,
        "bucket_configuration_applied": False,
    }
    if client is not None:
        # A local restore may have been altered after its checkpoint was written.
        # Revalidate the complete staged inventory before *any* S3 writes.
        _verify_checkpoint(dst, verified)
        # On error, retain local staging for inspection and allow a later
        # explicit S3 --resume. Never silently clean up recoverable data.
        result["s3"] = s3_recovery.restore_s3(client, bucket, s3_export, resume=resume)
        final = s3_recovery.verify_target_s3(client, bucket, s3_export, strict=True)
        # The S3 verifier returns a report on mismatches; it need not raise.
        # Never report successful recovery until the complete namespace matches.
        if (
            final.get("complete") is not True
            or final.get("missing") != 0
            or final.get("unexpected") != 0
            or final.get("verified") != verified["s3_objects"]
        ):
            raise ValueError("Post-restore S3 verification failed; staging retained for explicit recovery")
        # S3 operations must not silently yield success if local staged
        # artifacts were changed during the remote copy.
        _verify_checkpoint(dst, verified)
        result["s3_verification"] = final
        if bucket_configuration is not None:
            # Always preflight source identity; leave remote configuration untouched
            # unless explicitly requested by the operator.
            preview = s3_bucket_configuration.restore(client, bucket, bucket_configuration, apply=False)
            result["bucket_configuration_preview"] = preview
            if apply_bucket_configuration:
                # Resumption of an already-complete configuration is idempotent.
                # A *partial* application is deliberately never replayed: setters
                # could overwrite operator changes or violate immutability rules.
                before = s3_bucket_configuration.compare_remote(client, bucket, bucket_configuration)
                if before["complete"]:
                    result["bucket_configuration_applied"] = True
                    result["bucket_configuration_already_present"] = True
                else:
                    if resume:
                        raise ValueError("Incomplete S3 configuration on resume; manual reconciliation required")
                    applied = s3_bucket_configuration.restore(
                        client,
                        bucket,
                        bucket_configuration,
                        apply=True,
                        allow_delete_absent=delete_absent_bucket_configuration,
                    )
                    if applied.get("dry_run") is not False:
                        raise ValueError("S3 configuration was not applied")
                    result["bucket_configuration_applied"] = True
                after = s3_bucket_configuration.compare_remote(client, bucket, bucket_configuration)
                if not after["complete"]:
                    raise ValueError("S3 configuration postcheck failed: " + ", ".join(after["mismatches"]))
                result["bucket_configuration_postcheck"] = after
                result["bucket_configuration_postcheck_required"] = False
        # Bucket configuration setters can also change the remote namespace,
        # and the local stage can be mutated while remote settings are applied.
        # Revalidate both before returning a successful recovery report.
        _verify_checkpoint(dst, verified)
        if apply_bucket_configuration:
            final_after_configuration = s3_recovery.verify_target_s3(client, bucket, s3_export, strict=True)
            if (
                final_after_configuration.get("complete") is not True
                or final_after_configuration.get("missing") != 0
                or final_after_configuration.get("unexpected") != 0
                or final_after_configuration.get("verified") != verified["s3_objects"]
            ):
                raise ValueError("S3 destination changed during recovery finalization")
            result["s3_verification"] = final_after_configuration
        _verify_checkpoint(dst, verified)
    return result


def _verify_staged_unlocked(
    attestation,
    bundle,
    s3_export,
    destination,
    *,
    client=None,
    bucket=None,
    bucket_configuration=None,
    verify_remote=False,
    hmac_key_file=None,
    require_authentication=False,
):
    """Read-only recovery inspection; never imports, restores, or activates.

    This verifies staged bytes and optionally the entire remote object namespace.
    It does not assert PostgreSQL target consistency or distributed writer fencing.
    """
    root = Path(destination).absolute()
    if root.is_symlink() or not root.is_dir() or root.parent.is_symlink():
        raise ValueError("Recovery staging must be an existing real directory")
    if (client is None) != (bucket is None):
        raise ValueError("S3 client and bucket must be supplied together")
    if verify_remote and client is None:
        raise ValueError("Remote verification requires a client and bucket")
    certified = recovery_set.verify(
        attestation,
        bundle,
        s3_export,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    checkpoint = _verify_checkpoint(root, certified)
    result = {
        "verified": True,
        "read_only": True,
        "destination": str(root),
        "database_imported_recorded": checkpoint["database_imported"],
        "files_verified": len(checkpoint["files"]),
        "remote_verified": False,
        "activation_required": True,
    }
    if verify_remote:
        report = s3_recovery.verify_target_s3(client, bucket, s3_export, strict=True)
        if (
            report.get("complete") is not True
            or report.get("missing") != 0
            or report.get("unexpected") != 0
            or report.get("verified") != certified["s3_objects"]
        ):
            raise ValueError("Remote S3 destination does not match attested recovery set")
        # A read-only remote check can take long enough for staged content to
        # change; do not certify a mixed-time view of local and remote data.
        _verify_checkpoint(root, certified)
        result["remote_verified"] = True
        result["s3_verification"] = report
    return result


def preflight_only(
    attestation,
    bundle,
    s3_export,
    destination,
    *,
    client=None,
    bucket=None,
    bucket_configuration=None,
    hmac_key_file=None,
    require_authentication=False,
    strict=True,
):
    """Non-mutating source and destination preflight for an offline recovery.

    Does not allocate the staging lock, restore PostgreSQL, or write to S3.
    It is an advisory snapshot, NOT a promise of subsequent atomic recovery.
    """
    dst = Path(destination).absolute()
    if dst.parent.is_symlink() or not dst.parent.is_dir():
        raise ValueError("Recovery destination parent must be a real directory")
    if dst.is_symlink() or dst.exists():
        raise FileExistsError("Preflight destination must be unused")
    if (client is None) != (bucket is None):
        raise ValueError("S3 client and bucket must be supplied together")
    verified = recovery_set.verify(
        attestation,
        bundle,
        s3_export,
        bucket_configuration=bucket_configuration,
        hmac_key_file=hmac_key_file,
        require_authentication=require_authentication,
    )
    report = {
        "verified": True,
        "read_only": True,
        "destination": str(dst),
        "source_objects": verified["s3_objects"],
        "database_imported": False,
        "activation_required": True,
        "s3_preflight": None,
    }
    if client is not None:
        remote = recovery_set.preflight(
            attestation,
            bundle,
            s3_export,
            client,
            bucket,
            strict=strict,
            bucket_configuration=bucket_configuration,
            hmac_key_file=hmac_key_file,
            require_authentication=require_authentication,
        )
        if remote.get("destination_state") != "empty":
            raise ValueError("Recovery destination S3 namespace is not empty")
        report["s3_preflight"] = remote
    return report


def verify_staged(
    attestation,
    bundle,
    s3_export,
    destination,
    *,
    client=None,
    bucket=None,
    bucket_configuration=None,
    verify_remote=False,
    hmac_key_file=None,
    require_authentication=False,
):
    """Verify a recovery set under the same destination lock as staging.

    Shared locks permit parallel readers while refusing concurrent writers.
    The lock inode is not removed, ensuring readers cannot bypass a writer.
    """
    if (client is None) != (bucket is None):
        raise ValueError("S3 client and bucket must be supplied together")
    if verify_remote and client is None:
        raise ValueError("Remote verification requires a client and bucket")
    dst = Path(destination).absolute()
    parent = dst.parent
    if parent.is_symlink() or not parent.is_dir():
        raise ValueError("Recovery destination parent must be a real directory")
    lock_path = parent / ("." + dst.name + ".recovery.lock")
    # Do not CREATE a lock during a nominally read-only verification. Staging
    # creates and retains this lock, so its absence signals an unsafe stage.
    try:
        fd = os.open(lock_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except FileNotFoundError as exc:
        raise ValueError("Missing recovery destination lock") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or (info.st_mode & 0o077):
            raise ValueError("Unsafe recovery lock file")
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Recovery destination is currently being modified") from exc
        _assert_lock_identity(fd, lock_path)
        result = _verify_staged_unlocked(
            attestation,
            bundle,
            s3_export,
            destination,
            client=client,
            bucket=bucket,
            bucket_configuration=bucket_configuration,
            verify_remote=verify_remote,
            hmac_key_file=hmac_key_file,
            require_authentication=require_authentication,
        )
        _assert_lock_identity(fd, lock_path)
        return result
    finally:
        os.close(fd)


def _assert_lock_identity(fd, path):
    """Reject a detached/replaced lock inode before reporting success."""
    held = os.fstat(fd)
    try:
        linked = path.lstat()
    except FileNotFoundError as exc:
        raise ValueError("Recovery lock disappeared during operation") from exc
    if (
        not stat.S_ISREG(held.st_mode)
        or held.st_nlink != 1
        or (held.st_mode & 0o077)
        or not stat.S_ISREG(linked.st_mode)
        or (held.st_dev, held.st_ino) != (linked.st_dev, linked.st_ino)
        or linked.st_nlink != 1
    ):
        raise ValueError("Recovery lock was replaced during operation")


def stage(
    attestation,
    bundle,
    s3_export,
    destination,
    *,
    client=None,
    bucket=None,
    resume=False,
    strict=True,
    postgres_destination=None,
    postgres_source=None,
    bucket_configuration=None,
    apply_bucket_configuration=False,
    delete_absent_bucket_configuration=False,
    hmac_key_file=None,
    require_authentication=False,
):
    """Serialize restore attempts for a staging destination across local processes.

    An adjacent 0600 lock file is retained on disk: unlinking it would allow
    concurrent processes to acquire distinct inodes. This guards cooperative
    local restores only, not remote writer isolation or remote S3 concurrency.
    """
    dst = Path(destination).absolute()
    parent = dst.parent
    if not parent.is_dir() or parent.is_symlink():
        raise ValueError("Recovery destination parent must be a real directory")
    lock_path = parent / ("." + dst.name + ".recovery.lock")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or (info.st_mode & 0o077):
            raise ValueError("Unsafe recovery lock file")
        # Nonblocking failure prevents indefinitely hung recovery operators.
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another recovery already owns this destination") from exc
        # A replaced lock pathname would let a second process lock a new inode.
        # Verify the pathname still points to this descriptor after acquisition.
        _assert_lock_identity(fd, lock_path)
        result = _stage_unlocked(
            attestation,
            bundle,
            s3_export,
            destination,
            client=client,
            bucket=bucket,
            resume=resume,
            strict=strict,
            postgres_destination=postgres_destination,
            postgres_source=postgres_source,
            bucket_configuration=bucket_configuration,
            apply_bucket_configuration=apply_bucket_configuration,
            delete_absent_bucket_configuration=delete_absent_bucket_configuration,
            hmac_key_file=hmac_key_file,
            require_authentication=require_authentication,
        )
        _assert_lock_identity(fd, lock_path)
        return result
    finally:
        os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Stage an attested offline recovery without activating it")
    parser.add_argument("attestation")
    parser.add_argument("bundle")
    parser.add_argument("s3_export")
    parser.add_argument("destination")
    parser.add_argument("--bucket")
    parser.add_argument("--endpoint-url")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--verify-only", action="store_true", help="Read-only recheck of previously staged recovery")
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="Validate sources and a fresh destination without staging or remote writes",
    )
    parser.add_argument(
        "--verify-remote",
        action="store_true",
        help="Also verify restored S3 namespace (requires --verify-only and --bucket)",
    )
    parser.add_argument("--hmac-key-file", help="Protected HMAC key used to authenticate the recovery-set attestation")
    parser.add_argument("--require-authentication", action="store_true", help="Reject unauthenticated recovery sets")
    parser.add_argument(
        "--bucket-configuration", help="Attested bucket metadata; verified only, never automatically applied"
    )
    parser.add_argument(
        "--apply-bucket-configuration",
        action="store_true",
        help="Explicitly apply attested S3 settings after verified object restore; never activates server",
    )
    parser.add_argument(
        "--delete-absent-bucket-configuration",
        action="store_true",
        help="Explicitly delete reversible S3 settings absent in the attested source",
    )
    parser.add_argument("--strict", action="store_true", default=True)
    parser.add_argument("--postgres-destination", help="Existing empty PostgreSQL database URL for import")
    parser.add_argument("--postgres-source", help="Original PostgreSQL database URL (identity guard)")
    args = parser.parse_args(argv)
    if args.verify_only and args.preflight_only:
        parser.error("--verify-only and --preflight-only are mutually exclusive")
    if args.verify_remote and not args.verify_only:
        parser.error("--verify-remote requires --verify-only")
    if args.verify_only and (
        args.resume
        or args.postgres_destination
        or args.postgres_source
        or args.apply_bucket_configuration
        or args.delete_absent_bucket_configuration
    ):
        parser.error("--verify-only cannot be combined with mutating or resume options")
    if args.preflight_only and (
        args.resume
        or args.postgres_destination
        or args.postgres_source
        or args.apply_bucket_configuration
        or args.delete_absent_bucket_configuration
    ):
        parser.error("--preflight-only cannot be combined with mutating or resume options")
    if args.resume and not args.bucket:
        parser.error("--resume requires --bucket")
    try:
        client = None
        if args.bucket:
            import boto3

            client = boto3.client("s3", endpoint_url=args.endpoint_url)
        operation = verify_staged if args.verify_only else (preflight_only if args.preflight_only else stage)
        options = (
            {"verify_remote": args.verify_remote}
            if args.verify_only
            else {"strict": args.strict}
            if args.preflight_only
            else {
                "resume": args.resume,
                "strict": args.strict,
                "postgres_destination": args.postgres_destination,
                "postgres_source": args.postgres_source,
                "apply_bucket_configuration": args.apply_bucket_configuration,
                "delete_absent_bucket_configuration": args.delete_absent_bucket_configuration,
            }
        )
        result = operation(
            args.attestation,
            args.bundle,
            args.s3_export,
            args.destination,
            client=client,
            bucket=args.bucket,
            bucket_configuration=args.bucket_configuration,
            hmac_key_file=args.hmac_key_file,
            require_authentication=args.require_authentication,
            **options,
        )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Recovery staging failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
