"""Operator-fenced coordinated offline capture of DB/POSIX and the entire S3 bucket.

A held write-freeze must cover every source, including the PostgreSQL dump.
This module never claims online consistency and never stops remote writers itself.
"""

from __future__ import annotations

import os
import stat
from contextlib import contextmanager, nullcontext
from pathlib import Path

from . import offline_bundle, recovery_set, s3_recovery, s3_bucket_configuration, source_consistency
from .mirror_fencing import distributed_mirror_lock


class CaptureError(RuntimeError):
    """A coordinated capture could not be certified."""


@contextmanager
def _exclusive_capture_parent(parent):
    """Serialize captures using a lock bound to the original parent inode.

    A directory rename/symlink swap must not redirect lock acquisition to a
    different tree, or silently certify a capture after the lock is detached.
    """
    import fcntl

    parent = Path(parent)
    directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    fd = None
    try:
        original = os.fstat(directory_fd)

        def assert_parent():
            current = parent.lstat()
            if not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != (
                original.st_dev,
                original.st_ino,
            ):
                raise CaptureError("Capture parent directory was replaced while locked")

        assert_parent()
        fd = os.open(
            ".packsphere-capture.lock",
            os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=directory_fd,
        )
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise CaptureError("Capture lock must be a single-link regular file")
        os.fchmod(fd, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise CaptureError("Another coordinated capture is active at this destination") from exc

        def assert_lock_identity():
            current = os.stat(".packsphere-capture.lock", dir_fd=directory_fd, follow_symlinks=False)
            actual = os.fstat(fd)

            def identity(x):
                return (x.st_dev, x.st_ino, x.st_nlink)

            if (
                identity(before) != identity(actual)
                or identity(actual) != identity(current)
                or not stat.S_ISREG(current.st_mode)
            ):
                raise CaptureError("Capture lock pathname changed: replaced while held")

        assert_lock_identity()
        assert_parent()
        try:
            yield
            assert_lock_identity()
            assert_parent()
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        if fd is not None:
            os.close(fd)
        os.close(directory_fd)


def _revoke_late_completion(target, directory_identity, attestation_identity):
    """Best-effort revoke after a lost distributed lock or freeze.

    All mutations use a descriptor for the verified original directory. A
    pathname lstat followed by pathname unlink is vulnerable to directory
    replacement between those calls, including a symlink to unrelated data.
    """
    fd = None
    try:
        fd = os.open(target, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        current = os.fstat(fd)
        if not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != directory_identity:
            return
        # A failure to inspect/create/durably write the incomplete marker
        # must not prevent revoking the attestation of this failed capture.
        # A pre-existing marker is never opened for writing or replaced.
        try:
            try:
                os.stat(".capture-incomplete", dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                try:
                    marker_fd = os.open(
                        ".capture-incomplete",
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                        0o600,
                        dir_fd=fd,
                    )
                except FileExistsError:
                    pass  # Concurrent creation: preserve the other marker.
                else:
                    try:
                        os.write(marker_fd, b"PackSphere incomplete coordinated capture\n")
                        os.fsync(marker_fd)
                    finally:
                        os.close(marker_fd)
        except OSError:
            # Best-effort marker publication is separate from revocation.
            # Never let marker I/O errors preserve a published attestation.
            pass
        try:
            entry = os.stat("recovery-set.json", dir_fd=fd, follow_symlinks=False)
            if (
                stat.S_ISREG(entry.st_mode)
                and entry.st_nlink == 1
                and (entry.st_dev, entry.st_ino) == attestation_identity
            ):
                os.unlink("recovery-set.json", dir_fd=fd)
        except FileNotFoundError:
            pass
        os.fsync(fd)
    except OSError:
        pass  # Never hide the original fencing/freeze error.
    finally:
        if fd is not None:
            os.close(fd)


def capture(
    database_file,
    artifact_root,
    client,
    bucket,
    destination,
    *,
    freeze_assertion,
    configuration=None,
    secrets=None,
    secrets_passphrase_file=None,
    capture_bucket_configuration=True,
    max_objects=100000,
    max_bytes=100 * 1024**3,
    expected_freeze_token=None,
    verify_local_sources=False,
    distributed_lock_engine=None,
    distributed_lock_resource=None,
    require_distributed_lock=False,
    require_strict_fencing=False,
    attestation_hmac_key_file=None,
):
    """Capture and attest while a caller-enforced freeze remains valid.

    freeze_assertion is a callable that MUST verify a real external write barrier
    and raise, or return exactly True; checked at every phase boundary. A stale
    or non-atomic freeze oracle does not make this safe in distributed deployments.
    Failure retains partial files for forensic inspection; there is no activation.
    """
    # A fail-closed deployment policy, in addition to the caller-enforced
    # writer freeze. These checks do not themselves stop external writers.
    if require_strict_fencing:
        # Strict mode must produce cryptographically authenticated recovery
        # evidence and capture bucket configuration alongside object bytes.
        if attestation_hmac_key_file is None:
            raise CaptureError("Strict capture requires an attestation HMAC key file")
        if not capture_bucket_configuration:
            raise CaptureError("Strict capture requires bucket configuration capture")
        try:
            recovery_set._key_material(attestation_hmac_key_file)
        except (OSError, recovery_set.RecoverySetError) as exc:
            raise CaptureError("Strict capture requires a valid protected attestation key") from exc
        if expected_freeze_token is None or isinstance(expected_freeze_token, bool):
            raise CaptureError("Strict capture requires a non-boolean freeze generation token")
        if not verify_local_sources:
            raise CaptureError("Strict capture requires local source inventory verification")
        if distributed_lock_engine is None:
            raise CaptureError("Strict capture requires a PostgreSQL distributed lock")
        if not isinstance(distributed_lock_resource, str) or not distributed_lock_resource.strip():
            raise CaptureError("Strict capture requires a distributed resource identity")
    if not callable(freeze_assertion):
        raise CaptureError("A callable external freeze assertion is mandatory")
    target = Path(destination).absolute()
    if target.is_symlink() or target.exists() or not target.parent.is_dir() or target.parent.is_symlink():
        raise CaptureError("Capture destination must be new under a real directory")

    def check():
        proof = freeze_assertion()
        if expected_freeze_token is None:
            valid = proof is True
        else:
            # Bind every phase to a non-reusable external fencing generation.
            # Booleans, including True == 1, are never valid generation tokens.
            valid = type(proof) is type(expected_freeze_token) and proof == expected_freeze_token
        if not valid:
            raise CaptureError("Write freeze is not verifiably held for this generation")

    if require_distributed_lock and distributed_lock_engine is None:
        raise CaptureError("A PostgreSQL distributed capture lock is required")
    if distributed_lock_engine is not None:
        if (
            not isinstance(distributed_lock_resource, str)
            or not distributed_lock_resource
            or len(distributed_lock_resource) > 200
        ):
            raise CaptureError("Explicit distributed capture resource identity required")
        # An independent advisory-lock namespace avoids collision with mirror
        # publication locks. All cooperating nodes must use the same resource.
        distributed_context = distributed_mirror_lock(
            distributed_lock_engine, "coordinated-capture:" + distributed_lock_resource
        )
    else:
        if distributed_lock_resource is not None:
            raise CaptureError("Distributed capture resource supplied without lock engine")
        distributed_context = nullcontext(lambda: None)

    completed_identity = None
    try:
        with distributed_context as assert_distributed_lock:

            def guarded_check():
                assert_distributed_lock()
                check()

            guarded_check()
            # Local lock prevents simultaneous captures from this host; the
            # PostgreSQL session lock serializes cooperating capture hosts.
            with _exclusive_capture_parent(target.parent):
                result = _capture_locked(
                    target,
                    guarded_check,
                    database_file,
                    artifact_root,
                    client,
                    bucket,
                    configuration,
                    secrets,
                    secrets_passphrase_file,
                    capture_bucket_configuration,
                    max_objects,
                    max_bytes,
                    verify_local_sources,
                    attestation_hmac_key_file,
                )
                directory_info = target.lstat()
                attestation_info = (target / "recovery-set.json").lstat()
                completed_identity = (
                    (directory_info.st_dev, directory_info.st_ino),
                    (attestation_info.st_dev, attestation_info.st_ino),
                )
                # Keep the local capture mutex held while certifying the last
                # freeze generation. Otherwise a second local capture may
                # enter between publication and this last certification.
                guarded_check()
            # The local lock's exit checks its inode identity; validate the
            # distributed session and freeze again after that check as well.
            # Any failure after publication revokes our own attestation.
            guarded_check()
        return result
    except BaseException:
        if completed_identity is not None:
            _revoke_late_completion(target, *completed_identity)
        raise


def _capture_locked(
    target,
    check,
    database_file,
    artifact_root,
    client,
    bucket,
    configuration,
    secrets,
    secrets_passphrase_file,
    capture_bucket_configuration,
    max_objects,
    max_bytes,
    verify_local_sources,
    attestation_hmac_key_file=None,
):
    if target.exists() or target.is_symlink():
        raise CaptureError("Capture destination was created concurrently")
    check()
    # Atomic creation, with no following of a preexisting destination symlink.
    try:
        target.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise CaptureError("Capture destination was created concurrently") from exc
    if not stat.S_ISDIR(target.lstat().st_mode) or target.stat().st_mode & 0o077:
        raise CaptureError("Unsafe capture destination permissions")
    directory_identity = target.lstat()

    def validate_destination():
        current = target.lstat()
        if not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != (
            directory_identity.st_dev,
            directory_identity.st_ino,
        ):
            raise CaptureError("Capture destination directory was replaced")

    bundle = target / "database-posix.bundle"
    export = target / "s3-objects"
    config = target / "bucket-configuration.json"
    attestation = target / "recovery-set.json"
    incomplete = target / ".capture-incomplete"
    # Fail-closed on power loss: a capture is unusable until this marker is
    # removed and fsynced after every verification and the final freeze check.
    marker_fd = os.open(incomplete, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        os.write(marker_fd, b"PackSphere incomplete coordinated capture\n")
        os.fsync(marker_fd)
        marker_identity = os.fstat(marker_fd)
    finally:
        os.close(marker_fd)
    dir_fd = os.open(target, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)
    attestation_identity = None
    try:
        baseline = source_consistency.inventory(database_file, artifact_root) if verify_local_sources else None

        def witness():
            # Recheck the complete local source at each backend boundary. A
            # cooperative freeze oracle alone cannot detect a rogue local writer.
            if baseline is not None and source_consistency.inventory(database_file, artifact_root) != baseline:
                raise CaptureError("Local source files changed during capture; refusing attestation")

        check()
        offline_bundle.create(
            database_file,
            artifact_root,
            bundle,
            quiesced=True,
            configuration=configuration,
            secrets=secrets,
            secrets_passphrase_file=secrets_passphrase_file,
            assert_freeze=check,
        )
        witness()
        check()
        s3_recovery.export_s3(
            client,
            bucket,
            export,
            all_namespaces=True,
            max_objects=max_objects,
            max_bytes=max_bytes,
            verify_source_after=True,
            assert_freeze=check,
        )
        witness()
        check()
        if capture_bucket_configuration:
            s3_bucket_configuration.capture(client, bucket, config, assert_freeze=check)
        witness()
        check()
        check()
        # Filesystem durability for top-level entries before attestation.
        parent_fd = os.open(target, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
        recovery_set.create(
            bundle,
            export,
            attestation,
            writers_stopped=True,
            bucket_configuration=config if capture_bucket_configuration else None,
            hmac_key_file=attestation_hmac_key_file,
        )
        # Only our own attestation may be retired if a later phase fails.
        evidence_info = attestation.lstat()
        if not stat.S_ISREG(evidence_info.st_mode) or evidence_info.st_nlink != 1:
            raise CaptureError("Capture attestation must be a single-link regular file")
        attestation_identity = (evidence_info.st_dev, evidence_info.st_ino)
        witness()
        check()
        # Readers must still refuse this set until finalization below.
        result = recovery_set._verify_contents(
            attestation,
            bundle,
            export,
            bucket_configuration=config if capture_bucket_configuration else None,
            hmac_key_file=attestation_hmac_key_file,
            require_authentication=attestation_hmac_key_file is not None,
        )
        if not isinstance(result, dict) or result.get("verified") is not True:
            raise CaptureError("Recovery set verification did not explicitly succeed")
        check()
        # Make both the completed attestation and its directory entry durable.
        fd = os.open(target, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        witness()
        check()
        validate_destination()
        # Finalize through a descriptor of the original capture directory.
        # Checking the path and then unlinking by path would allow a rename or
        # symlink swap to redirect removal to an unrelated recovery set.
        final_fd = os.open(target, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            original = os.fstat(final_fd)
            if (original.st_dev, original.st_ino) != (directory_identity.st_dev, directory_identity.st_ino):
                raise CaptureError("Capture destination directory was replaced before finalization")
            validate_destination()
            marker_info = os.stat(".capture-incomplete", dir_fd=final_fd, follow_symlinks=False)
            if (
                not stat.S_ISREG(marker_info.st_mode)
                or marker_info.st_nlink != 1
                or marker_info.st_dev != marker_identity.st_dev
                or marker_info.st_ino != marker_identity.st_ino
                or marker_info.st_ctime_ns != marker_identity.st_ctime_ns
                or marker_info.st_mtime_ns != marker_identity.st_mtime_ns
                or marker_info.st_size != marker_identity.st_size
            ):
                raise CaptureError("Capture completion marker was replaced")
            try:
                os.unlink(".capture-incomplete", dir_fd=final_fd)
                os.fsync(final_fd)
                witness()
                check()
                validate_destination()
                return {
                    "complete": True,
                    "attestation": str(attestation),
                    "bundle": str(bundle),
                    "s3_export": str(export),
                    "bucket_configuration": str(config) if capture_bucket_configuration else None,
                }
            except BaseException:
                # Retain the original directory descriptor even if its path
                # was renamed during finalization. Never leave that directory
                # certified after a failed last-phase check.
                try:
                    try:
                        os.stat(".capture-incomplete", dir_fd=final_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        marker_fd = os.open(
                            ".capture-incomplete",
                            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                            0o600,
                            dir_fd=final_fd,
                        )
                        try:
                            os.write(marker_fd, b"PackSphere incomplete coordinated capture\n")
                            os.fsync(marker_fd)
                        finally:
                            os.close(marker_fd)
                except OSError:
                    pass
                try:
                    evidence = os.stat("recovery-set.json", dir_fd=final_fd, follow_symlinks=False)
                    if (
                        stat.S_ISREG(evidence.st_mode)
                        and evidence.st_nlink == 1
                        and (evidence.st_dev, evidence.st_ino) == attestation_identity
                    ):
                        os.unlink("recovery-set.json", dir_fd=final_fd)
                    os.fsync(final_fd)
                except OSError:
                    pass
                raise
        finally:
            os.close(final_fd)
    except BaseException:
        # Work through an fd bound to the original directory, not through a
        # pathname that may have been swapped for a symlink during capture.
        # A failed cleanup never masks the original exception.
        try:
            directory_fd = os.open(target, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
            try:
                current = os.fstat(directory_fd)
                if (current.st_dev, current.st_ino) == (directory_identity.st_dev, directory_identity.st_ino):
                    try:
                        marker_info = os.stat(".capture-incomplete", dir_fd=directory_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        marker_fd = os.open(
                            ".capture-incomplete",
                            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                            0o600,
                            dir_fd=directory_fd,
                        )
                        try:
                            os.write(marker_fd, b"PackSphere incomplete coordinated capture\n")
                            os.fsync(marker_fd)
                        finally:
                            os.close(marker_fd)
                    if attestation_identity is not None:
                        try:
                            evidence = os.stat("recovery-set.json", dir_fd=directory_fd, follow_symlinks=False)
                            if (
                                stat.S_ISREG(evidence.st_mode)
                                and evidence.st_nlink == 1
                                and (evidence.st_dev, evidence.st_ino) == attestation_identity
                            ):
                                os.unlink("recovery-set.json", dir_fd=directory_fd)
                        except FileNotFoundError:
                            pass
                    os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass  # Best-effort rollback; preserve the originating capture error.
        raise
