"""Bounded, portable audit archives with authenticated page manifest.

Bundle directories must be private and new. Every page is individually bounded and
verified before inclusion; manifest authenticates ordering and file membership.
"""

import hashlib
import hmac
import json
import os
import re
import stat
from pathlib import Path
from . import audit_evidence

MAX_PAGE_BYTES = 8 * 1024 * 1024
MAX_PAGES = 100000
_PAGE = re.compile(r"page-[0-9]{8}\.json\Z")


def _encode(value):
    return audit_evidence._canonical(value)


def _save(path, content):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        Path(path).unlink(missing_ok=True)
        raise


def _read(directory, name, max_bytes):
    if name != "manifest.json" and not _PAGE.fullmatch(name):
        raise ValueError("Invalid audit bundle member")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(name, flags, dir_fd=directory)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > max_bytes:
            raise ValueError("Unsafe audit bundle member")
        parts = []
        amount = 0
        while True:
            chunk = os.read(fd, min(65536, max_bytes + 1 - amount))
            if not chunk:
                break
            amount += len(chunk)
            if amount > max_bytes:
                raise ValueError("Oversized audit bundle member")
            parts.append(chunk)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise ValueError("Audit bundle member changed during reading")
        return b"".join(parts)
    finally:
        os.close(fd)


def _decode(data):
    def unique(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("Duplicate audit bundle JSON key")
            d[k] = v
        return d

    def reject_constant(value):
        raise ValueError("Nonfinite bundle JSON value")

    return json.loads(data, object_pairs_hook=unique, parse_constant=reject_constant)


def export(db, destination, *, tenant_id=None, page_size=1000, key=None):
    audit_evidence._key(key)
    if type(page_size) is not int or not 1 <= page_size <= audit_evidence.MAX_RECORDS:
        raise ValueError("Invalid page size")
    folder = Path(destination)
    folder.mkdir(mode=0o700)
    pages = []
    after = 0
    ceiling = None
    count = 0
    try:
        for index in range(MAX_PAGES):
            page = audit_evidence.snapshot_page(
                db, tenant_id=tenant_id, after_id=after, through_id=ceiling, limit=page_size, key=key
            )
            ceiling = page["through_id"]
            raw = _encode(page)
            if len(raw) > MAX_PAGE_BYTES:
                raise ValueError("Audit page too large; reduce page size")
            name = f"page-{index:08d}.json"
            _save(folder / name, raw)
            pages.append({"name": name, "sha256": hashlib.sha256(raw).hexdigest(), "count": page["count"]})
            count += page["count"]
            after = page["next_cursor"]
            if not page["has_more"]:
                break
        else:
            raise ValueError("Audit bundle page count exceeded")
        manifest = {
            "schema": "packsphere.audit.bundle.v1",
            "tenant_id": tenant_id,
            "through_id": ceiling,
            "count": count,
            "pages": pages,
        }
        if key is not None:
            manifest["hmac_sha256"] = hmac.new(key, _encode(manifest), hashlib.sha256).hexdigest()
        _save(folder / "manifest.json", _encode(manifest))
        return {"pages": len(pages), "count": count, "through_id": ceiling, "output": str(folder)}
    except BaseException:
        # Never leave what looks like a complete bundle on error.
        for item in folder.iterdir():
            if item.is_file() or item.is_symlink():
                item.unlink()
        folder.rmdir()
        raise


def verify(directory, *, key=None, require_authentication=False):
    audit_evidence._key(key)
    fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        raw = _read(fd, "manifest.json", MAX_PAGE_BYTES)
        manifest = _decode(raw)
        if not isinstance(manifest, dict):
            raise ValueError("Invalid audit bundle manifest")
        signed = "hmac_sha256" in manifest
        fields = {"schema", "tenant_id", "through_id", "count", "pages"}
        if (
            set(manifest) != fields | ({"hmac_sha256"} if signed else set())
            or manifest["schema"] != "packsphere.audit.bundle.v1"
        ):
            raise ValueError("Invalid audit bundle schema")
        if require_authentication and not signed:
            raise ValueError("Authenticated bundle required")
        if signed:
            signature = manifest["hmac_sha256"]
            unsigned = {k: v for k, v in manifest.items() if k != "hmac_sha256"}
            if (
                key is None
                or not isinstance(signature, str)
                or not hmac.compare_digest(hmac.new(key, _encode(unsigned), hashlib.sha256).hexdigest(), signature)
            ):
                raise ValueError("Bundle HMAC verification failed")
        pages = manifest["pages"]
        if not isinstance(pages, list) or not 1 <= len(pages) <= MAX_PAGES:
            raise ValueError("Invalid bundle page count")
        if (
            (
                manifest["tenant_id"] is not None
                and (type(manifest["tenant_id"]) is not int or manifest["tenant_id"] < 1)
            )
            or type(manifest["count"]) is not int
            or manifest["count"] < 0
            or type(manifest["through_id"]) is not int
            or manifest["through_id"] < 0
        ):
            raise ValueError("Invalid bundle totals")
        previous = None
        count = 0
        expected = {"manifest.json"}
        for index, descriptor in enumerate(pages):
            name = f"page-{index:08d}.json"
            if (
                not isinstance(descriptor, dict)
                or set(descriptor) != {"name", "sha256", "count"}
                or descriptor["name"] != name
            ):
                raise ValueError("Invalid audit bundle page descriptor")
            if type(descriptor["count"]) is not int or descriptor["count"] < 0:
                raise ValueError("Invalid bundle page count")
            data = _read(fd, name, MAX_PAGE_BYTES)
            if not isinstance(descriptor["sha256"], str) or not hmac.compare_digest(
                hashlib.sha256(data).hexdigest(), descriptor["sha256"]
            ):
                raise ValueError("Audit bundle page digest mismatch")
            page = _decode(data)
            audit_evidence.verify_page(page, key=key, require_authentication=require_authentication)
            if (
                page["tenant_id"] != manifest["tenant_id"]
                or page["through_id"] != manifest["through_id"]
                or descriptor["count"] != page["count"]
            ):
                raise ValueError("Audit bundle page metadata mismatch")
            if index == 0 and page["after_id"] != 0:
                raise ValueError("Audit bundle must begin at zero")
            if previous is not None and (not previous["has_more"] or previous["next_cursor"] != page["after_id"]):
                raise ValueError("Audit bundle discontinuity")
            previous = page
            count += page["count"]
            expected.add(name)
        if previous["has_more"] or count != manifest["count"]:
            raise ValueError("Incomplete audit bundle")
        actual = set(os.listdir(fd))
        if actual != expected:
            raise ValueError("Unexpected audit bundle members")
        return {
            "verified": True,
            "authenticated": signed,
            "count": count,
            "pages": len(pages),
            "through_id": manifest["through_id"],
            "tenant_id": manifest["tenant_id"],
        }
    finally:
        os.close(fd)
