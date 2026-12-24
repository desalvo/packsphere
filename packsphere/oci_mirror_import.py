"""Import a verified OCI image-layout snapshot through PackSphere's authorized v2 API.

Import via the registry endpoints, not by copying into tenant storage: this preserves
quota admission, publication validation and access controls. This is an offline,
operator-initiated import; not yet an automatic OCI registry-to-registry mirror.
"""

from __future__ import annotations
import argparse
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path
import re
import urllib.request
import urllib.error

from .http_request import http_request

_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
_NAME = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")
_TAG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_MEDIA = {
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}


class ImportErrorOCI(ValueError):
    pass


def _strict_json_bytes(raw):
    """Reject ambiguous JSON and non-standard numeric values in OCI metadata."""

    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ImportErrorOCI("Duplicate OCI JSON property")
            result[key] = value
        return result

    def reject_constant(value):
        raise ImportErrorOCI("Non-finite OCI JSON number")

    try:
        return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ImportErrorOCI("Invalid OCI JSON") from exc


def _json(path, max_len=4 * 1024 * 1024):
    """Load a pinned regular file exactly once and verify it was not changed."""
    path = Path(path)
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    except OSError as exc:
        raise ImportErrorOCI("Unsafe OCI JSON") from exc
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > max_len:
            raise ImportErrorOCI("Unsafe or excessive OCI JSON")
        data = bytearray()
        while len(data) <= max_len:
            chunk = os.read(fd, min(65536, max_len + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        after = os.fstat(fd)

        def fields(v):
            return (v.st_dev, v.st_ino, v.st_nlink, v.st_size, v.st_mtime_ns, v.st_ctime_ns)

        if len(data) > max_len or len(data) != before.st_size or fields(before) != fields(after):
            raise ImportErrorOCI("OCI JSON modified while reading")
        return _strict_json_bytes(bytes(data))
    finally:
        os.close(fd)


# Only small metadata can be returned as bytes. Layers are streamed, including
# during the second, just-before-publication verification.
MAX_IMPORT_BLOB = 4 * 1024**2
DEFAULT_LAYER_BYTES = 500 * 1024**2
MAX_LAYER_BYTES = 100 * 1024**3


def validate_layer_limit(limit):
    if type(limit) is not int or not 1 <= limit <= MAX_LAYER_BYTES:
        raise ImportErrorOCI("Invalid OCI layer byte limit")
    return limit


def _verify_blob(root, digest, size, limit, destination=None):
    """Hash a pinned descriptor, optionally writing a verified private snapshot."""
    match = _DIGEST.fullmatch(digest) if isinstance(digest, str) else None
    if not match or (size is not None and (type(size) is not int or size < 0 or size > limit)):
        raise ImportErrorOCI("Unsupported OCI digest or excessive descriptor size")
    root = Path(root)
    path = root / "blobs" / "sha256" / match[1]
    if root.is_symlink() or (root / "blobs").is_symlink() or (root / "blobs" / "sha256").is_symlink():
        raise ImportErrorOCI("Unsafe OCI blob directory")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as exc:
        raise ImportErrorOCI("Missing or unsafe OCI blob") from exc
    try:
        before = os.fstat(fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size > limit
            or (size is not None and before.st_size != size)
        ):
            raise ImportErrorOCI("Unsafe OCI blob size or type")
        checksum = hashlib.sha256()
        total = 0
        while total <= before.st_size:
            part = os.read(fd, min(1024**2, before.st_size + 1 - total))
            if not part:
                break
            total += len(part)
            checksum.update(part)
            if destination is not None:
                destination.write(part)
        after = os.fstat(fd)
        if (
            total != before.st_size
            or (before.st_dev, before.st_ino, before.st_nlink, before.st_mtime_ns, before.st_ctime_ns, before.st_size)
            != (after.st_dev, after.st_ino, after.st_nlink, after.st_mtime_ns, after.st_ctime_ns, after.st_size)
            or checksum.hexdigest() != match[1]
        ):
            raise ImportErrorOCI("OCI blob changed or failed digest verification")
    finally:
        os.close(fd)


def _verified_blob_bytes(root, digest, size=None):
    from io import BytesIO

    data = BytesIO()
    _verify_blob(root, digest, size, MAX_IMPORT_BLOB, data)
    return data.getvalue()


def _blob(root, digest, size=None):
    _verified_blob_bytes(root, digest, size)
    return Path(root) / "blobs" / "sha256" / digest[7:]


def _descriptor(value, limit=MAX_IMPORT_BLOB):
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("mediaType"), str)
        or not isinstance(value.get("digest"), str)
        or type(value.get("size")) is not int
        or value["size"] < 0
    ):
        raise ImportErrorOCI("Invalid OCI descriptor")
    if not _DIGEST.fullmatch(value["digest"]) or value["size"] > limit:
        raise ImportErrorOCI("Unsupported OCI digest or excessive blob")
    return value


def plan_oci_import(layout: Path, tag="latest", *, max_layer_bytes=DEFAULT_LAYER_BYTES):
    """Validate entire reachable OCI graph before any remote write."""
    validate_layer_limit(max_layer_bytes)
    layout = Path(layout)
    if layout.is_symlink() or not layout.is_dir() or not isinstance(tag, str) or not _TAG.fullmatch(tag):
        raise ImportErrorOCI("Unsafe OCI layout or tag")
    layout_meta = _json(layout / "oci-layout", 4096)
    if not isinstance(layout_meta, dict) or layout_meta.get("imageLayoutVersion") != "1.0.0":
        raise ImportErrorOCI("Unsupported OCI layout")
    index = _json(layout / "index.json")
    if not isinstance(index, dict) or index.get("schemaVersion", 2) != 2:
        raise ImportErrorOCI("Invalid OCI index")
    entries = index.get("manifests")
    if not isinstance(entries, list) or len(entries) != 1:
        raise ImportErrorOCI("OCI index must select exactly one root manifest")
    root = _descriptor(entries[0])
    layers = {}
    manifests = []
    visited = {}

    def visit(desc, depth):
        if depth > 8 or len(visited) > 1024:
            raise ImportErrorOCI("OCI graph too large")
        desc = _descriptor(desc)
        if desc["digest"] in visited:
            if visited[desc["digest"]] != (desc["size"], desc["mediaType"]):
                raise ImportErrorOCI("Inconsistent OCI manifest descriptors")
            return
        visited[desc["digest"]] = (desc["size"], desc["mediaType"])
        media = desc["mediaType"]
        if media not in _MEDIA:
            raise ImportErrorOCI("Unsupported OCI manifest media type")
        body = _strict_json_bytes(_verified_blob_bytes(layout, desc["digest"], desc["size"]))
        if not isinstance(body, dict) or body.get("schemaVersion") != 2:
            raise ImportErrorOCI("Unsupported manifest schema")
        if media.endswith("index.v1+json") or media.endswith("manifest.list.v2+json"):
            children = body.get("manifests")
            if not isinstance(children, list) or not children or len(children) > 1024:
                raise ImportErrorOCI("Invalid OCI index descriptors")
            for child in children:
                visit(child, depth + 1)
        else:
            children = body.get("layers")
            config = body.get("config")
            if not isinstance(children, list) or len(children) > 1024:
                raise ImportErrorOCI("Invalid OCI image layers")
            for child in [config, *children]:
                d = _descriptor(child, max_layer_bytes)
                previous = layers.get(d["digest"])
                if previous is None:
                    _verify_blob(layout, d["digest"], d["size"], max_layer_bytes)
                    layers[d["digest"]] = d
                elif previous["size"] != d["size"]:
                    raise ImportErrorOCI("Inconsistent OCI layer descriptors")
        manifests.append(desc)

    visit(root, 0)
    # Deduplicate while preserving dependency order.
    layers = list(layers.values())
    return {"root": root, "blobs": layers, "manifests": manifests, "tag": tag, "layout": layout}


def import_layout(
    layout,
    base_url,
    tenant,
    project,
    tag="latest",
    token_file=None,
    dry_run=False,
    timeout=120,
    *,
    max_layer_bytes=DEFAULT_LAYER_BYTES,
):
    from urllib.parse import urlsplit

    validate_layer_limit(max_layer_bytes)
    options = {} if max_layer_bytes == DEFAULT_LAYER_BYTES else {"max_layer_bytes": max_layer_bytes}
    plan = plan_oci_import(Path(layout), tag, **options)
    if not _NAME.fullmatch(tenant) or not _NAME.fullmatch(project):
        raise ImportErrorOCI("Invalid tenant or project")
    parsed = urlsplit(base_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ImportErrorOCI("OCI registry endpoint must be HTTPS without embedded credentials")
    result = {"blobs": len(plan["blobs"]), "manifests": len(plan["manifests"]), "tag": tag, "dry_run": dry_run}
    if dry_run:
        return result
    secret = Path(token_file) if token_file else None
    if secret is None:
        raise ImportErrorOCI("A restricted token file is required")
    try:
        token_fd = os.open(secret, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    except OSError as exc:
        raise ImportErrorOCI("Unsafe registry token file") from exc
    try:
        before = os.fstat(token_fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size <= 0
            or before.st_size > 4096
            or before.st_mode & 0o077
        ):
            raise ImportErrorOCI("Unsafe registry token")
        raw = bytearray()
        while len(raw) <= 4096:
            part = os.read(token_fd, 4097 - len(raw))
            if not part:
                break
            raw.extend(part)
        after = os.fstat(token_fd)

        def identity(v):
            return (v.st_dev, v.st_ino, v.st_nlink, v.st_size, v.st_mtime_ns, v.st_ctime_ns)

        if len(raw) > 4096 or len(raw) != before.st_size or identity(before) != identity(after):
            raise ImportErrorOCI("Registry token changed during read")
        try:
            token = bytes(raw).decode("utf-8").strip()
        except UnicodeDecodeError as exc:
            raise ImportErrorOCI("Registry token is not UTF-8") from exc
    finally:
        os.close(token_fd)
    if not token or "\n" in token or "\r" in token:
        raise ImportErrorOCI("Empty or malformed token")
    base = base_url.rstrip("/") + "/v2/" + tenant + "/" + project

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, fp, code, msg, headers, newurl):
            raise ImportErrorOCI("OCI registry redirects are not permitted with bearer tokens")

    opener = urllib.request.build_opener(NoRedirect)

    def call(method, url, data=None, media=None, length=None):
        headers = {"Authorization": "Bearer " + token}
        if length is not None:
            headers["Content-Length"] = str(length)
        if media:
            headers["Content-Type"] = media
        req = http_request(url, method=method, data=data, headers=headers)
        with opener.open(req, timeout=timeout) as r:
            if r.status < 200 or r.status >= 300:
                raise ImportErrorOCI("Registry rejected OCI import")
            return r.status

    for desc in plan["blobs"]:
        with tempfile.TemporaryFile(mode="w+b") as snapshot:
            _verify_blob(plan["layout"], desc["digest"], desc["size"], max_layer_bytes, snapshot)
            snapshot.seek(0)
            call(
                "POST",
                base + "/blobs/uploads/?digest=" + desc["digest"],
                snapshot,
                "application/octet-stream",
                desc["size"],
            )
    for desc in plan["manifests"]:
        payload = _verified_blob_bytes(plan["layout"], desc["digest"], desc["size"])
        call("PUT", base + "/manifests/" + desc["digest"], payload, desc["mediaType"])
    root = plan["root"]
    call(
        "PUT",
        base + "/manifests/" + tag,
        _verified_blob_bytes(plan["layout"], root["digest"], root["size"]),
        root["mediaType"],
    )
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description="Verify OCI layout and import through tenant registry API")
    p.add_argument("layout")
    p.add_argument("base_url")
    p.add_argument("tenant")
    p.add_argument("project")
    p.add_argument("--tag", default="latest")
    p.add_argument("--token-file")
    p.add_argument("--max-layer-bytes", type=int, default=DEFAULT_LAYER_BYTES)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    print(
        json.dumps(
            import_layout(
                a.layout,
                a.base_url,
                a.tenant,
                a.project,
                a.tag,
                a.token_file,
                a.dry_run,
                max_layer_bytes=a.max_layer_bytes,
            )
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
