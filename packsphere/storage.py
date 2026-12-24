"""Storage abstraction for content-addressed tenant artifacts.

POSIX mounts (local, NFS, CephFS) must be mounted by the operator; no runtime
mounting or privileged subprocess execution is performed by PackSphere.
S3 supports AWS S3 and S3-compatible endpoints such as Ceph RGW.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from contextlib import contextmanager, nullcontext

from .writer_fencing import coordinated_writer_lock
from pathlib import Path
from typing import Iterator

HASH = re.compile(r"[a-f0-9]{64}\Z")


class StorageError(RuntimeError):
    pass


def object_key(tenant_id: int, digest: str) -> str:
    if tenant_id <= 0 or not HASH.fullmatch(digest):
        raise ValueError("Invalid object coordinates")
    return f"tenants/{tenant_id}/blobs/sha256/{digest[:2]}/{digest}"


class PosixStore:
    def __init__(self, root: Path, *, fencing_engine=None, fencing_resource=None):
        if (fencing_engine is None) != (fencing_resource is None):
            raise ValueError("Writer fencing engine and resource must be configured together")
        self.root = Path(root).resolve()
        self.fencing_engine, self.fencing_resource = fencing_engine, fencing_resource

    def _write_fence(self):
        if self.fencing_engine is None:
            return nullcontext(lambda: None)
        return coordinated_writer_lock(self.fencing_engine, self.fencing_resource)

    def _path(self, tenant_id: int, digest: str) -> Path:
        object_key(tenant_id, digest)
        return self.root / str(tenant_id) / digest

    def put(self, tenant_id: int, digest: str, source: Path):
        with self._write_fence() as assert_fence:
            assert_fence()
            target = self._path(tenant_id, digest)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                raise StorageError("Object location is a symlink")
            if not target.exists():
                os.replace(source, target)
                # The caller fsyncs staged contents. Persist the rename and,
                # when the tenant is new, its parent entry before commit.
                for directory in (target.parent, self.root):
                    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
            elif self._digest(target) != digest:
                raise StorageError("Existing object integrity failure")
            assert_fence()
            return target

    @staticmethod
    def _digest(path: Path) -> str:
        hasher = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    @contextmanager
    def materialize(self, tenant_id: int, digest: str) -> Iterator[Path]:
        path = self._path(tenant_id, digest)
        if path.is_symlink() or not path.is_file() or self._digest(path) != digest:
            raise StorageError("Stored artifact unavailable or corrupted")
        yield path


class S3Store:
    """S3 artifact store; key names never depend on user-provided filenames.

    Uses AWS default credentials chain or configured endpoint credentials.
    Supports checksummed downloads and server-side encryption options.
    """

    def __init__(
        self,
        bucket: str,
        *,
        endpoint_url: str | None = None,
        region_name: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        encryption: str = "AES256",
        client=None,
        fencing_engine=None,
        fencing_resource=None,
    ):
        if not bucket or "/" in bucket:
            raise ValueError("Invalid bucket")
        if encryption not in ("AES256", "aws:kms", "none"):
            raise ValueError("Invalid encryption type")
        if (fencing_engine is None) != (fencing_resource is None):
            raise ValueError("Writer fencing engine and resource must be configured together")
        self.fencing_engine, self.fencing_resource = fencing_engine, fencing_resource
        self.bucket, self.encryption = bucket, encryption
        if client is None:
            try:
                import boto3
            except ImportError as exc:
                raise StorageError("Install packsphere[s3] to use S3 storage") from exc
            kwargs = {
                "endpoint_url": endpoint_url,
                "region_name": region_name,
                "aws_access_key_id": access_key,
                "aws_secret_access_key": secret_key,
            }
            client = boto3.client("s3", **{key: val for key, val in kwargs.items() if val is not None})
        self.client = client

    def put(self, tenant_id: int, digest: str, source: Path):
        fence = (
            coordinated_writer_lock(self.fencing_engine, self.fencing_resource)
            if self.fencing_engine is not None
            else nullcontext(lambda: None)
        )
        with fence as assert_fence:
            assert_fence()
            key = object_key(tenant_id, digest)
            if PosixStore._digest(source) != digest:
                raise StorageError("Artifact digest mismatch before uploading to S3")
            args = {"Metadata": {"sha256": digest}}
            if self.encryption != "none":
                args["ServerSideEncryption"] = self.encryption
            try:
                with source.open("rb") as stream:
                    self.client.upload_fileobj(stream, self.bucket, key, ExtraArgs=args)
            except Exception as exc:
                raise StorageError("S3 upload failed") from exc
            assert_fence()
            return key

    @contextmanager
    def materialize(self, tenant_id: int, digest: str) -> Iterator[Path]:
        key = object_key(tenant_id, digest)
        fd, filename = tempfile.mkstemp(prefix="packsphere-s3-")
        path = Path(filename)
        try:
            with os.fdopen(fd, "wb") as stream:
                try:
                    self.client.download_fileobj(self.bucket, key, stream)
                except Exception as exc:
                    raise StorageError("S3 object unavailable") from exc
                stream.flush()
                os.fsync(stream.fileno())
            if PosixStore._digest(path) != digest:
                raise StorageError("S3 downloaded artifact integrity failure")
            yield path
        finally:
            path.unlink(missing_ok=True)


def make_store(settings, *, fencing_engine=None, fencing_resource=None):
    if (fencing_engine is None) != (fencing_resource is None):
        raise ValueError("Writer fencing engine and resource must be configured together")
    mode = settings.storage_backend.lower()
    if mode in ("local", "nfs", "cephfs"):
        return PosixStore(Path(settings.storage_root), fencing_engine=fencing_engine, fencing_resource=fencing_resource)
    if mode == "s3":
        return S3Store(
            settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url or None,
            region_name=settings.s3_region or None,
            access_key=settings.s3_access_key or None,
            secret_key=settings.s3_secret_key or None,
            encryption=settings.s3_encryption,
            fencing_engine=fencing_engine,
            fencing_resource=fencing_resource,
        )
    raise ValueError("Supported storage backends: local, nfs, cephfs, s3")
