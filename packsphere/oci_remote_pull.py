"""Safe remote OCI registry pull to a verified local OCI image layout.

This is an operator-triggered, offline staging action. Import the result with
packsphere-oci-layout-import to enforce destination tenant quotas and RBAC.
"""

from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import ctypes
import tempfile
from urllib.parse import quote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler

from .oci_bearer import PullError, RegistryAuth, read_secret as _token  # noqa: F401 - compatibility

from .oci_mirror_import import (
    DEFAULT_LAYER_BYTES,
    validate_layer_limit,
    ImportErrorOCI,
    _DIGEST,
    _MEDIA,
    _TAG,
    plan_oci_import,
)

MAX_JSON = 4 * 1024 * 1024
MAX_OBJECTS = 2048
MAX_DEPTH = 8


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PullError("Registry redirect blocked (credentials must not be forwarded)")


def _safe_base(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise PullError("Registry must be an HTTPS origin without embedded credentials or path")
    return value.rstrip("/")


def _safe_repo(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-z0-9]+(?:[._-][a-z0-9]+)*(?:/[a-z0-9]+(?:[._-][a-z0-9]+)*)*", value
    ):
        raise PullError("Invalid repository name")
    return value


def _safe_reference(value):
    if not isinstance(value, str) or not (_TAG.fullmatch(value) or _DIGEST.fullmatch(value)):
        raise PullError("Invalid tag or digest")
    return value


def pull_registry(
    base_url,
    repository,
    reference,
    output,
    *,
    token_file=None,
    bearer_realm=None,
    bearer_service=None,
    basic_file=None,
    max_layer_bytes=DEFAULT_LAYER_BYTES,
    max_bytes=20 * 1024**3,
    timeout=90,
):
    """Retrieve and validate an entire image graph, commit atomically to a new directory."""
    base = _safe_base(base_url)
    repo = _safe_repo(repository)
    ref = _safe_reference(reference)
    auth = RegistryAuth(repo, token_file, bearer_realm, bearer_service, basic_file)
    try:
        validate_layer_limit(max_layer_bytes)
    except ImportErrorOCI as error:
        raise PullError(str(error)) from error
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise PullError("Destination must not exist")
    if not output.parent.is_dir() or output.parent.is_symlink():
        raise PullError("Parent directory unavailable or unsafe")
    if type(max_bytes) is not int or max_bytes <= 0:
        raise PullError("Invalid byte limit")
    # No redirect forwarding with a bearer token, even to another path on origin.
    opener = build_opener(_NoRedirect)
    prefix = base + "/v2/" + "/".join(quote(seg, safe="") for seg in repo.split("/"))
    bytes_read = 0
    objects = 0

    def fetch(kind, ident, expected=None, destination=None, size_limit=MAX_JSON):
        """Stream verified data directly to a private file; manifests remain bounded in RAM."""
        nonlocal bytes_read, objects
        objects += 1
        if objects > MAX_OBJECTS:
            raise PullError("Too many registry objects")
        target = prefix + "/" + kind + "/" + quote(ident, safe=":")
        headers = {"Accept": ", ".join(sorted(_MEDIA))} if kind == "manifests" else {}
        digest = hashlib.sha256()
        data = bytearray() if destination is None else None
        received = 0
        handle = None
        try:
            if destination is not None:
                handle = open(destination, "xb")
            with auth.open(opener, target, headers, timeout) as response:
                status = getattr(response, "status", 200)
                if not 200 <= status < 300:
                    raise PullError("Registry request failed")
                while True:
                    remaining = max_bytes - bytes_read
                    if remaining < 0:
                        raise PullError("Registry byte limit exceeded")
                    block = response.read(min(1024 * 1024, remaining + 1, size_limit - received + 1))
                    if not block:
                        break
                    bytes_read += len(block)
                    received += len(block)
                    if received > size_limit:
                        raise PullError("Registry object exceeds descriptor or metadata limit")
                    if bytes_read > max_bytes:
                        raise PullError("Registry byte limit exceeded")
                    digest.update(block)
                    if handle is not None:
                        handle.write(block)
                    else:
                        data.extend(block)
                        if len(data) > MAX_JSON:
                            raise PullError("Manifest too large")
            actual = "sha256:" + digest.hexdigest()
            if expected is not None and actual != expected:
                raise PullError("Remote descriptor checksum mismatch")
            if kind == "blobs" and actual != ident:
                raise PullError("Remote blob checksum mismatch")
            if handle is not None:
                handle.flush()
                os.fsync(handle.fileno())
            return (bytes(data) if data is not None else None), actual, received
        except BaseException:
            if handle is not None:
                handle.close()
                Path(destination).unlink(missing_ok=True)
                handle = None
            raise
        finally:
            if handle is not None:
                handle.close()

    stage = Path(tempfile.mkdtemp(prefix=".oci-pull-", dir=output.parent))
    try:
        (stage / "blobs" / "sha256").mkdir(parents=True)
        (stage / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}\n')
        visited = set()

        def save_blob(digest, data):
            path = stage / "blobs" / "sha256" / digest.split(":", 1)[1]
            if not path.exists():
                path.write_bytes(data)

        def visit(digest, expected_size=None, depth=0, initial=None):
            if depth > MAX_DEPTH or len(visited) > MAX_OBJECTS:
                raise PullError("OCI graph exceeds limits")
            if digest in visited:
                return
            raw = initial if initial is not None else fetch("manifests", digest, expected=digest)[0]
            if expected_size is not None and len(raw) != expected_size:
                raise PullError("Manifest size mismatch")
            if "sha256:" + hashlib.sha256(raw).hexdigest() != digest:
                raise PullError("Manifest digest mismatch")
            try:
                body = json.loads(raw)
            except (ValueError, UnicodeError) as exc:
                raise PullError("Invalid manifest JSON") from exc
            if not isinstance(body, dict) or body.get("schemaVersion") != 2:
                raise PullError("Unsupported OCI manifest")
            visited.add(digest)
            save_blob(digest, raw)
            if "manifests" in body:
                children = body["manifests"]
                if not isinstance(children, list) or not children or len(children) > MAX_OBJECTS:
                    raise PullError("Invalid manifest list")
                for child in children:
                    descriptor(child)
                    visit(child["digest"], child["size"], depth + 1)
            else:
                descriptors = [body.get("config"), *(body.get("layers") or [])]
                if not isinstance(body.get("layers"), list):
                    raise PullError("Invalid layers")
                for child in descriptors:
                    descriptor(child)
                    if child["size"] > max_layer_bytes:
                        raise PullError("Layer exceeds maximum byte limit")
                    p = stage / "blobs" / "sha256" / child["digest"][7:]
                    if not p.exists():
                        if child["size"] > max_bytes - bytes_read:
                            raise PullError("Registry byte limit exceeded")
                        _, _, size = fetch("blobs", child["digest"], destination=p, size_limit=child["size"])
                        if size != child["size"]:
                            raise PullError("Blob size mismatch")

        def descriptor(value):
            if (
                not isinstance(value, dict)
                or not isinstance(value.get("mediaType"), str)
                or not _DIGEST.fullmatch(str(value.get("digest", "")))
                or type(value.get("size")) is not int
                or value["size"] < 0
            ):
                raise PullError("Invalid descriptor")

        raw, root_digest, _ = fetch("manifests", ref, expected=ref if ref.startswith("sha256:") else None)
        visit(root_digest, initial=raw)
        # Derive mediaType from a validated manifest body, not an untrusted response header.
        top = json.loads(raw)
        if "manifests" in top:
            media = "application/vnd.oci.image.index.v1+json"
        else:
            media = "application/vnd.oci.image.manifest.v1+json"
        (stage / "index.json").write_text(
            json.dumps(
                {"schemaVersion": 2, "manifests": [{"mediaType": media, "digest": root_digest, "size": len(raw)}]},
                sort_keys=True,
            )
            + "\n"
        )
        try:
            plan = plan_oci_import(stage, max_layer_bytes=max_layer_bytes)
        except ImportErrorOCI as exc:
            raise PullError(str(exc)) from exc
        # Linux renameat2 RENAME_NOREPLACE makes concurrent publishers fail closed.
        libc = ctypes.CDLL(None, use_errno=True)
        renameat2 = getattr(libc, "renameat2", None)
        if renameat2 is None:
            raise PullError("Atomic no-replace publication requires Linux renameat2")
        renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        renameat2.restype = ctypes.c_int
        if renameat2(-100, os.fsencode(stage), -100, os.fsencode(output), 1) != 0:
            raise PullError("Atomic OCI publication failed: " + os.strerror(ctypes.get_errno()))
        return {
            "reference": ref,
            "root_digest": root_digest,
            "bytes_downloaded": bytes_read,
            "manifests": len(plan["manifests"]),
            "blobs": len(plan["blobs"]),
            "directory": str(output),
        }
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fetch a verified remote OCI image into a new OCI layout")
    parser.add_argument("registry")
    parser.add_argument("repository")
    parser.add_argument("reference")
    parser.add_argument("output")
    parser.add_argument("--token-file")
    parser.add_argument("--bearer-realm")
    parser.add_argument("--bearer-service")
    parser.add_argument("--basic-file")
    parser.add_argument("--max-layer-bytes", type=int, default=DEFAULT_LAYER_BYTES)
    parser.add_argument("--max-bytes", type=int, default=20 * 1024**3)
    args = parser.parse_args(argv)
    print(
        json.dumps(
            pull_registry(
                args.registry,
                args.repository,
                args.reference,
                args.output,
                token_file=args.token_file,
                max_bytes=args.max_bytes,
                bearer_realm=args.bearer_realm,
                bearer_service=args.bearer_service,
                basic_file=args.basic_file,
                max_layer_bytes=args.max_layer_bytes,
            )
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
