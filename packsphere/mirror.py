"""Scheduled, non-destructive remote repository mirroring.

Mirrors are staged and atomically published as snapshots; the current snapshot
is never modified in place. Configuration is trusted administrator input and
must be held in a root-readable file. External locations remain untrusted.
"""

from __future__ import annotations

import argparse
import signal
import ssl
import threading
import ftplib
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
from defusedxml import ElementTree as SecureET
from defusedxml.common import DefusedXmlException

from .http_request import http_request
from .path_index import FileIndex


class MirrorError(ValueError):
    pass


MAX_MIRROR_FILES = 100000


def _check_file_collision(paths: FileIndex, relative: str) -> None:
    if paths.count >= MAX_MIRROR_FILES:
        raise MirrorError("Mirror file count limit exceeded")
    if not paths.add(relative):
        raise MirrorError("Duplicate or colliding source path")


def safe_name(value: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 120
        or value.startswith(".")
        or not all(c.isalnum() or c in "._-" for c in value)
    ):
        raise MirrorError("Invalid mirror name")
    return value


def safe_path(value: str) -> str:
    if not isinstance(value, str) or "\\" in value or len(value) > 2048 or not value.isprintable():
        raise MirrorError("Invalid remote path")
    p = PurePosixPath(value)
    if (
        value.startswith("/")
        or not value
        or any(v in ("..", ".", "") for v in value.split("/"))
        or p.as_posix() != value
    ):
        raise MirrorError("Unsafe remote path")
    return value


def load_config(path: str | Path) -> dict:
    location = Path(path)
    if location.is_symlink() or not location.is_file():
        raise MirrorError("Configuration must be a regular file")
    data = json.loads(location.read_text())
    if not isinstance(data, dict) or not isinstance(data.get("mirrors"), list):
        raise MirrorError("Expected mirrors list")
    names = set()
    for entry in data["mirrors"]:
        if not isinstance(entry, dict):
            raise MirrorError("Invalid mirror entry")
        name = safe_name(entry.get("name"))
        if name in names:
            raise MirrorError("Duplicate mirror")
        names.add(name)
        if entry.get("protocol") not in ("http", "https", "webdav", "webdavs", "ftp", "ftps", "s3", "rsync", "scp"):
            raise MirrorError("Unsupported protocol")
        if type(entry.get("interval_seconds", 86400)) is not int or entry.get("interval_seconds", 86400) < 60:
            raise MirrorError("Minimum interval is 60 seconds")
        if type(entry.get("max_bytes", 10737418240)) is not int or entry.get("max_bytes", 10737418240) < 1:
            raise MirrorError("Invalid max_bytes")
        if "tenant_slug" in entry and (
            not isinstance(entry["tenant_slug"], str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", entry["tenant_slug"])
        ):
            raise MirrorError("Invalid tenant_slug")
        if type(entry.get("retain_snapshots", 3)) is not int or not 1 <= entry.get("retain_snapshots", 3) <= 1000:
            raise MirrorError("retain_snapshots must be between 1 and 1000")
    return data


def _secret(entry: dict, key: str) -> str | None:
    path = entry.get(key + "_file")
    if not path:
        return None
    p = Path(path)
    if p.is_symlink() or not p.is_file() or (p.stat().st_mode & 0o077):
        raise MirrorError("Credential file must have restricted permissions")
    return p.read_text().strip()


class _MirrorRedirect(urllib.request.HTTPRedirectHandler):
    """Check the redirect target before urllib makes another request."""

    def __init__(self, base):
        self.base = base

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_download_url(self.base, newurl)
        if req.has_header("Authorization"):
            raise MirrorError("Authenticated mirror redirects are forbidden")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_http(base, request, *, timeout):
    return urllib.request.build_opener(_MirrorRedirect(base)).open(request, timeout=timeout)


def _http_files(entry: dict):
    base = entry["url"]
    protocol = entry["protocol"]
    parsed = urllib.parse.urlsplit(base)
    expected = "https" if protocol in ("https", "webdavs") else "http"
    if parsed.scheme != expected or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise MirrorError("Invalid HTTP source URL")
    if protocol in ("webdav", "webdavs"):
        request = http_request(base, method="PROPFIND", headers={"Depth": "infinity"}, allow_http=expected == "http")
        with _open_http(base, request, timeout=30) as r:
            _validate_download_url(base, r.url)
            xml = r.read(8 * 1024 * 1024 + 1)
        if len(xml) > 8 * 1024 * 1024:
            raise MirrorError("WebDAV listing too large")
        try:
            root = SecureET.fromstring(xml, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        except (DefusedXmlException, SecureET.ParseError) as exc:
            raise MirrorError("Unsafe or malformed WebDAV XML response") from exc
        base_path = urllib.parse.unquote(parsed.path).rstrip("/") + "/"
        responses = root.findall(".//{DAV:}response")
        if len(responses) > MAX_MIRROR_FILES:
            raise MirrorError("Mirror file count limit exceeded")
        for response in responses:
            href = response.findtext("{DAV:}href", default="")
            link = urllib.parse.urlsplit(urllib.parse.urljoin(base, href))
            if link.scheme != parsed.scheme or link.netloc != parsed.netloc:
                raise MirrorError("Cross-origin WebDAV entry")
            remote = urllib.parse.unquote(link.path)
            if remote.endswith("/") or not remote.startswith(base_path):
                continue
            relative = safe_path(remote[len(base_path) :])
            yield relative, urllib.parse.urljoin(base, href), None
    else:
        # Manifest is authoritative; directory listing HTML is intentionally unsupported.
        manifest_url = urllib.parse.urljoin(base.rstrip("/") + "/", "mirror-index.json")
        request = http_request(manifest_url, allow_http=expected == "http")
        with _open_http(base, request, timeout=30) as r:
            _validate_download_url(base, r.url)
            raw = r.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise MirrorError("Manifest too large")
        manifest = json.loads(raw)
        if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
            raise MirrorError("Expected mirror-index.json files list")
        if len(manifest["files"]) > MAX_MIRROR_FILES:
            raise MirrorError("Mirror file count limit exceeded")
        validated = []
        seen = FileIndex()
        for file in manifest["files"]:
            if not isinstance(file, dict) or not isinstance(file.get("path"), str):
                raise MirrorError("Invalid mirror manifest entry")
            path = safe_path(file["path"])
            _check_file_collision(seen, path)
            digest = file.get("sha256")
            if digest is not None and (
                not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
            ):
                raise MirrorError("Invalid SHA-256")
            validated.append(
                (path, urllib.parse.urljoin(base.rstrip("/") + "/", urllib.parse.quote(path, safe="/")), digest)
            )
        yield from validated


def _validate_download_url(base: str, target: str) -> None:
    origin = urllib.parse.urlsplit(base)
    final = urllib.parse.urlsplit(target)
    if (origin.scheme.lower(), origin.hostname, origin.port) != (final.scheme.lower(), final.hostname, final.port):
        raise MirrorError("Cross-origin or downgrade redirect forbidden")
    if final.username is not None or final.password is not None or final.fragment:
        raise MirrorError("Unsafe redirected URL")
    base_prefix = origin.path.rstrip("/") + "/"
    path = urllib.parse.unquote(final.path)
    if ".." in path.split("/") or "\\" in path or not path.startswith(urllib.parse.unquote(base_prefix)):
        raise MirrorError("Download escaped source repository")


def _reusable_snapshot(mirror_dir: Path) -> tuple[Path, dict[str, dict]] | None:
    """Fail closed for old snapshots; only verified inventory entries may be reused."""
    pointer = mirror_dir / "CURRENT"
    if pointer.is_symlink() or not pointer.is_file():
        return None
    name = pointer.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"snapshot-[0-9a-f]{32}", name):
        return None
    inventory_file = mirror_dir / ("inventory-" + name[9:] + ".json")
    if inventory_file.is_symlink() or not inventory_file.is_file():
        return None
    snapshot = mirror_dir / name
    try:
        inventory = json.loads(inventory_file.read_text(encoding="utf-8"))
        verify_snapshot(snapshot, inventory)
    except (OSError, ValueError, TypeError):
        return None
    return snapshot, {row["path"]: row for row in inventory["files"]}


def _download_http(entry: dict, stage: Path, budget: int, progress=None, previous=None) -> int:
    total = 0
    logical_bytes = 0
    seen = FileIndex()
    if entry.get("token_file") and entry["protocol"] not in ("https", "webdavs"):
        raise MirrorError("A bearer token requires HTTPS")
    auth = _secret(entry, "token")
    for relative, url, digest in _http_files(entry):
        _validate_download_url(entry["url"], url)
        _check_file_collision(seen, relative)
        dest = stage / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        if previous is not None and digest:
            old_root, known = previous
            old = known.get(relative)
            if old is not None and old.get("sha256") == digest:
                prior = old_root / relative
                # The old snapshot was verified before this cycle and is locked
                # against local mirror writers while the file is copied.
                if prior.is_file() and not prior.is_symlink():
                    with prior.open("rb") as src, dest.open("xb") as dst:
                        copied = 0
                        check = hashlib.sha256()
                        for block in iter(lambda: src.read(1024 * 1024), b""):
                            copied += len(block)
                            check.update(block)
                            dst.write(block)
                    logical_bytes += copied
                    if logical_bytes + total > budget:
                        raise MirrorError("Mirror byte limit exceeded")
                    if copied != old["size"] or check.hexdigest() != digest:
                        raise MirrorError("Previously published file changed during reuse")
                    if progress is not None:
                        progress({"event": "reused", "bytes_reused": copied, "path": relative})
                    continue
        req = http_request(url, headers={"Authorization": "Bearer " + auth} if auth else {}, allow_http=not auth)
        with _open_http(entry["url"], req, timeout=60) as response, dest.open("xb") as out:
            _validate_download_url(entry["url"], response.url)
            hasher = hashlib.sha256()
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if logical_bytes + total > budget:
                    raise MirrorError("Mirror byte limit exceeded")
                out.write(chunk)
                hasher.update(chunk)
                if progress is not None:
                    progress({"event": "transferring", "bytes_downloaded": total})
        if digest and hasher.hexdigest() != digest:
            raise MirrorError("Source checksum mismatch")
        if progress is not None:
            progress({"event": "file", "path": relative, "bytes_downloaded": total})
    return total


def _ftp_files(entry: dict, stage: Path, budget: int, progress=None) -> int:
    parsed = urllib.parse.urlsplit(entry["url"])
    if (
        parsed.scheme != entry["protocol"]
        or parsed.scheme not in ("ftp", "ftps")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise MirrorError("Invalid FTP URL")
    root = urllib.parse.unquote(parsed.path) or "/"
    if not root.isprintable() or ".." in root.split("/"):
        raise MirrorError("Invalid FTP root")
    if parsed.scheme == "ftps":
        # Explicit FTPS upgrades the control connection before login and protects data with PROT P.
        client = ftplib.FTP_TLS(context=ssl.create_default_context())  # noqa: S321 - verified FTPS
    else:
        if entry.get("username", "anonymous") != "anonymous" or entry.get("password_file"):
            raise MirrorError("FTP credentials require FTPS")
        client = ftplib.FTP()  # noqa: S321 - anonymous public mirrors only, no credentials
    client.connect(parsed.hostname, parsed.port or 21, timeout=30)
    try:
        client.login(entry.get("username", "anonymous"), _secret(entry, "password") or "anonymous@")
        if parsed.scheme == "ftps":
            client.prot_p()
        total = 0
        seen_ftp = FileIndex()

        def walk(remote: str, rel: str, depth: int):
            nonlocal total
            if depth > 20:
                raise MirrorError("FTP traversal too deep")
            for name, facts in client.mlsd(remote):
                if name in (".", ".."):
                    continue
                if "/" in name:
                    raise MirrorError("Invalid FTP entry")
                path = safe_path(rel + "/" + name if rel else name)
                full = remote.rstrip("/") + "/" + name
                kind = facts.get("type")
                if kind == "dir":
                    walk(full, path, depth + 1)
                elif kind == "file":
                    _check_file_collision(seen_ftp, path)
                    target = stage / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as out:

                        def write(data):
                            nonlocal total
                            total += len(data)
                            if total > budget:
                                raise MirrorError("Mirror byte limit exceeded")
                            out.write(data)
                            if progress is not None:
                                progress({"event": "transferring", "bytes_downloaded": total})

                        client.retrbinary("RETR " + full, write)
                    if progress is not None:
                        progress({"event": "file", "bytes_downloaded": total})

        walk(root, "", 0)
        return total
    finally:
        client.quit()


def _s3_files(entry: dict, stage: Path, budget: int, progress=None) -> int:
    try:
        import boto3
    except ImportError as exc:
        raise MirrorError("Install packsphere[s3] for S3 mirrors") from exc
    bucket = entry["bucket"]
    if not isinstance(bucket, str) or not bucket or len(bucket) > 255:
        raise MirrorError("Invalid S3 bucket")
    endpoint = entry.get("endpoint_url")
    if endpoint and (urllib.parse.urlsplit(endpoint).scheme != "https" or not urllib.parse.urlsplit(endpoint).hostname):
        raise MirrorError("S3 endpoint requires HTTPS")
    seen = FileIndex()
    prefix = entry.get("prefix", "").strip("/")
    if prefix:
        safe_path(prefix)
    client = boto3.client("s3", endpoint_url=endpoint)
    total = 0
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix + "/" if prefix else ""):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if prefix and not key.startswith(prefix + "/"):
                raise MirrorError("S3 object outside requested prefix")
            rel = key[len(prefix) + 1 :] if prefix else key
            if not rel or rel.endswith("/"):
                continue
            rel = safe_path(rel)
            _check_file_collision(seen, rel)
            if int(obj["Size"]) < 0:
                raise MirrorError("Invalid S3 object size")
            total += int(obj["Size"])
            if total > budget:
                raise MirrorError("Mirror byte limit exceeded")
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            client.download_file(bucket, key, str(target))
            if target.stat().st_size != int(obj["Size"]):
                raise MirrorError("Source object size changed during download")
            if progress is not None:
                progress({"event": "file", "bytes_downloaded": total})
    return total


def _external(entry: dict, stage: Path, budget: int) -> int:
    source = entry["source"]
    if not isinstance(source, str) or source.startswith("-") or "\n" in source or "\x00" in source:
        raise MirrorError("Invalid external source")
    if entry["protocol"] == "rsync":
        cmd = [
            "rsync",
            "-a",
            "--no-devices",
            "--no-specials",
            "--safe-links",
            "--",
            source.rstrip("/") + "/",
            str(stage) + "/",
        ]
    else:
        cmd = ["scp", "-r", "-B", "--", source, str(stage) + "/"]
    subprocess.run(cmd, check=True, timeout=3600, stdin=subprocess.DEVNULL)  # noqa: S603
    total = 0
    for path in stage.rglob("*"):
        if path.is_symlink():
            raise MirrorError("Remote mirror contains symlink")
        if path.is_file():
            total += path.stat().st_size
            if total > budget:
                raise MirrorError("Mirror byte limit exceeded")
    return total


def _atomic_json(path: Path, payload: dict) -> None:
    if path.is_symlink():
        raise MirrorError("Unsafe state file")
    fd, name = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def mirror_status(root: str | Path, name: str) -> dict:
    directory = Path(root) / safe_name(name)
    if directory.is_symlink():
        raise MirrorError("Unsafe mirror directory")
    state = directory / "state.json"
    if state.is_symlink():
        raise MirrorError("Unsafe mirror state")
    try:
        payload = json.loads(state.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"mirror": name, "status": "never-run", "last_success": None}
    except (ValueError, OSError) as exc:
        raise MirrorError("Invalid mirror state") from exc
    if not isinstance(payload, dict) or payload.get("mirror") != name:
        raise MirrorError("Invalid mirror state")
    return payload


def _prune_snapshots(directory: Path, retain: int) -> int:
    current = directory / "CURRENT"
    if current.is_symlink():
        raise MirrorError("Unsafe CURRENT pointer")
    current_name = current.read_text().strip() if current.exists() else None
    snapshots = sorted(
        (p for p in directory.iterdir() if p.name.startswith("snapshot-") and p.is_dir() and not p.is_symlink()),
        key=lambda p: p.stat().st_mtime_ns,
        reverse=True,
    )
    keep = {p.name for p in snapshots[:retain]}
    if current_name:
        keep.add(current_name)
    removed = 0
    for path in snapshots:
        if path.name not in keep:
            # Defensive refusal: do not traverse any remotely introduced symlink.
            if any(p.is_symlink() for p in path.rglob("*")):
                continue
            shutil.rmtree(path)
            inventory = directory / ("inventory-" + path.name[9:] + ".json")
            if inventory.is_symlink():
                raise MirrorError("Unsafe inventory link")
            inventory.unlink(missing_ok=True)
            removed += 1
    return removed


def snapshot_inventory(snapshot: Path) -> dict:
    if snapshot.is_symlink() or not snapshot.is_dir():
        raise MirrorError("Unsafe snapshot")
    records = []
    for item in sorted(snapshot.rglob("*")):
        if item.is_symlink() or not (item.is_file() or item.is_dir()):
            raise MirrorError("Unsafe snapshot member")
        if item.is_file():
            relative = safe_path(item.relative_to(snapshot).as_posix())
            hasher = hashlib.sha256()
            with item.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(block)
            records.append({"path": relative, "size": item.stat().st_size, "sha256": hasher.hexdigest()})
    return {"format": 1, "files": records}


def verify_snapshot(snapshot: str | Path, inventory: dict) -> dict:
    if not isinstance(inventory, dict) or inventory.get("format") != 1 or not isinstance(inventory.get("files"), list):
        raise MirrorError("Invalid snapshot inventory")
    actual = snapshot_inventory(Path(snapshot))
    if actual != inventory:
        raise MirrorError("Snapshot checksum or inventory mismatch")
    return {"verified": True, "files": len(actual["files"]), "bytes": sum(x["size"] for x in actual["files"])}


def run_mirror(
    entry: dict,
    root: str | Path,
    *,
    dry_run: bool = False,
    progress=None,
    pre_publish=None,
    publication_barrier=None,
    fencing_engine=None,
    fencing_resource=None,
) -> dict:
    """Fence the entire mirror mutation, not only its final CURRENT swap.

    Both the transfer and pruning can mutate captured POSIX content. The
    shared PostgreSQL advisory lock therefore spans all of those operations.
    """
    if (fencing_engine is None) != (fencing_resource is None):
        raise MirrorError("Mirror writer fencing requires both engine and resource")
    if fencing_engine is None:
        return _run_mirror_unfenced(
            entry,
            root,
            dry_run=dry_run,
            progress=progress,
            pre_publish=pre_publish,
            publication_barrier=publication_barrier,
        )
    from .writer_fencing import coordinated_writer_lock

    with coordinated_writer_lock(fencing_engine, fencing_resource) as assert_fence:

        def checked_pre_publish():
            assert_fence()
            if pre_publish is not None and pre_publish() is False:
                return False
            assert_fence()
            return True

        result = _run_mirror_unfenced(
            entry,
            root,
            dry_run=dry_run,
            progress=progress,
            pre_publish=checked_pre_publish,
            publication_barrier=publication_barrier,
        )
        assert_fence()
        return result


def _run_mirror_unfenced(
    entry: dict, root: str | Path, *, dry_run: bool = False, progress=None, pre_publish=None, publication_barrier=None
) -> dict:
    name = safe_name(entry["name"])
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink():
        raise MirrorError("Destination root is symlink")
    mirror_dir = root / name
    mirror_dir.mkdir(exist_ok=True)
    if mirror_dir.is_symlink():
        raise MirrorError("Mirror directory is symlink")
    import fcntl

    lock = mirror_dir / ".mirror.lock"
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Fail closed on a previous publication whose filesystem pointer was
        # exposed but whose database lease could not be confirmed. Operators
        # must audit/reconcile before any subsequent writer can advance CURRENT.
        pointer_path = mirror_dir / "CURRENT"
        state_path = mirror_dir / "state.json"
        intent_path = mirror_dir / ".publication-intent.json"
        if intent_path.is_symlink() or intent_path.exists():
            raise MirrorError("Unresolved publication intent; offline reconciliation required")
        if pointer_path.is_symlink() or state_path.is_symlink():
            raise MirrorError("Unsafe mirror publication metadata")
        if pointer_path.exists():
            try:
                from .mirror_reconcile import inspect_mirror

                inspection = inspect_mirror(root, name)
            except (ValueError, OSError, KeyError) as exc:
                raise MirrorError("Mirror publication requires offline reconciliation") from exc
            if inspection["reconciliation_required"]:
                raise MirrorError("Mirror publication requires offline reconciliation")
        elif state_path.exists():
            raise MirrorError("Mirror state exists without CURRENT; offline reconciliation required")
        # Capture the publisher-visible generation before downloads begin.
        # A remote worker can advance CURRENT while this worker stages bytes;
        # the resource-scoped PostgreSQL barrier must reject that stale view.
        baseline_pointer = pointer_path.read_bytes() if pointer_path.exists() else None
        baseline_state = state_path.read_bytes() if state_path.exists() else None
        with tempfile.TemporaryDirectory(prefix=".incoming-", dir=mirror_dir) as tmp:
            stage = Path(tmp)
            protocol = entry["protocol"]
            budget = entry.get("max_bytes", 10737418240)
            if protocol in ("http", "https", "webdav", "webdavs"):
                previous = _reusable_snapshot(mirror_dir) if protocol in ("http", "https") and not dry_run else None
                total = _download_http(entry, stage, budget, progress=progress, previous=previous)
            elif protocol in ("ftp", "ftps"):
                total = _ftp_files(entry, stage, budget, progress=progress)
            elif protocol == "s3":
                total = _s3_files(entry, stage, budget, progress=progress)
            else:
                total = _external(entry, stage, budget)
            files = 0
            for p in stage.rglob("*"):
                if p.is_symlink() or (not p.is_file() and not p.is_dir()):
                    raise MirrorError("Unsupported remote file type")
                if p.is_file():
                    files += 1
            if progress is not None:
                progress({"event": "download_complete", "files": files, "bytes_downloaded": total})
            if not dry_run:
                if pre_publish is not None and not pre_publish():
                    raise MirrorError("Mirror job lease expired before publication")
                snapshot_id = uuid.uuid4().hex
                final = mirror_dir / ("snapshot-" + snapshot_id)
                # Persist staged bytes and directory entries before exposing CURRENT.
                for staged_file in stage.rglob("*"):
                    if staged_file.is_file():
                        with staged_file.open("rb") as staged_stream:
                            os.fsync(staged_stream.fileno())
                inventory = snapshot_inventory(stage)
                inventory_path = mirror_dir / ("inventory-" + snapshot_id + ".json")
                published = False
                intent_written = False
                try:
                    os.rename(stage, final)
                    verify_snapshot(final, inventory)
                    _atomic_json(inventory_path, inventory)
                    sync_fd = os.open(mirror_dir, os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(sync_fd)
                    finally:
                        os.close(sync_fd)
                    if pre_publish is not None and not pre_publish():
                        raise MirrorError("Mirror job lease expired at publication barrier")
                    from contextlib import nullcontext

                    with publication_barrier() if publication_barrier is not None else nullcontext():
                        # Revalidate under the database's per-mirror transaction
                        # lock, not just the process-local filesystem flock.
                        if (
                            intent_path.is_symlink()
                            or intent_path.exists()
                            or pointer_path.is_symlink()
                            or state_path.is_symlink()
                        ):
                            raise MirrorError("Concurrent or uncertain mirror publication; reconcile offline")
                        live_pointer = pointer_path.read_bytes() if pointer_path.exists() else None
                        live_state = state_path.read_bytes() if state_path.exists() else None
                        if live_pointer != baseline_pointer or live_state != baseline_state:
                            raise MirrorError("Mirror generation changed while staging; retry from latest snapshot")
                        # Durable write-ahead intent: a crash between pointer swap,
                        # DB lease validation and state update cannot be ignored.
                        _atomic_json(
                            intent_path,
                            {
                                "version": 1,
                                "mirror": name,
                                "next_snapshot": final.name,
                                "previous_snapshot": pointer_path.read_text().strip()
                                if pointer_path.exists()
                                else None,
                            },
                        )
                        intent_written = True
                        # The barrier checks ownership immediately before the pointer swap.
                        pointer = mirror_dir / (".current-" + uuid.uuid4().hex + ".tmp")
                        try:
                            with pointer.open("x") as pointer_file:
                                pointer_file.write(final.name + "\n")
                                pointer_file.flush()
                                os.fsync(pointer_file.fileno())
                            os.replace(pointer, mirror_dir / "CURRENT")
                            published = True
                            # Durability must be established *inside* the DB
                            # ownership barrier, before its exit lease check.
                            directory_fd = os.open(mirror_dir, os.O_RDONLY | os.O_DIRECTORY)
                            try:
                                os.fsync(directory_fd)
                            finally:
                                os.close(directory_fd)
                            # Keep the durable state update inside the same database
                            # ownership barrier as CURRENT. The barrier validates the
                            # lease again *after* state is durable. On failure the intent
                            # remains for offline reconciliation, not automatic retry.
                            report = {
                                "mirror": name,
                                "protocol": protocol,
                                "files": files,
                                "bytes": total,
                                "dry_run": False,
                                "status": "ok",
                                "snapshot": final.name,
                                "last_success": time.time(),
                                "snapshots_pruned": 0,
                            }
                            _atomic_json(mirror_dir / "state.json", report)
                        finally:
                            pointer.unlink(missing_ok=True)
                except BaseException:
                    # Clean only this transaction's unpublished objects. Never delete a
                    # published snapshot, even if a later DB commit fails; a recovery
                    # operator must reconcile the CURRENT pointer in that case.
                    if not published:
                        if intent_written:
                            intent_path.unlink(missing_ok=True)
                        import shutil

                        if final.exists():
                            shutil.rmtree(final)
                        inventory_path.unlink(missing_ok=True)
                        sync_fd = os.open(mirror_dir, os.O_RDONLY | os.O_DIRECTORY)
                        try:
                            os.fsync(sync_fd)
                        finally:
                            os.close(sync_fd)
                    raise
                sync_fd = os.open(mirror_dir, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(sync_fd)
                finally:
                    os.close(sync_fd)
                # State and pointer are already durable and lease-checked. Keep
                # cleanup outside the barrier; pruning is best-effort and never
                # changes publication correctness.
                # Clear the durable intent only after both CURRENT and state are
                # persisted. An unexpected interruption leaves a visible alarm.
                intent_path.unlink(missing_ok=True)
                # Persist the *absence* of the journal before pruning any older
                # snapshot. A crash during garbage collection must not leave a
                # stale journal referring to already-pruned prior generations.
                intent_sync_fd = os.open(mirror_dir, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(intent_sync_fd)
                finally:
                    os.close(intent_sync_fd)
                # Once the publication is confirmed, garbage-collect older
                # snapshots. Never prune while publication intent is pending.
                removed = _prune_snapshots(mirror_dir, entry.get("retain_snapshots", 3))
                report["snapshots_pruned"] = removed
                directory_fd = os.open(mirror_dir, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
                if progress is not None:
                    progress({"event": "published", "files": files, "bytes_downloaded": total})
                return report
            return {
                "mirror": name,
                "protocol": protocol,
                "files": files,
                "bytes": total,
                "dry_run": True,
                "status": "ok",
            }


def main(argv=None):
    parser = argparse.ArgumentParser(description="PackSphere scheduled repository mirroring")
    parser.add_argument("--config", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mirror")
    parser.add_argument(
        "--status", action="store_true", help="Read persisted mirror status without connecting to remote servers"
    )
    parser.add_argument(
        "--verify-current", action="store_true", help="Verify CURRENT snapshot against stored SHA-256 inventory"
    )
    args = parser.parse_args(argv)
    # The standalone mirror CLI must honor the same recovery writer barrier
    # as the global queue worker; do not silently bypass a configured freeze.
    recovery_fence_resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
    recovery_fence_engine = None
    if recovery_fence_resource is not None and not (args.status or args.verify_current):
        from .config import Settings
        from .db import make_engine
        from .writer_fencing import writer_lock_key

        writer_lock_key(recovery_fence_resource)
        recovery_fence_engine = make_engine(Settings())
        if recovery_fence_engine.dialect.name != "postgresql":
            recovery_fence_engine.dispose()
            raise MirrorError("Recovery writer fencing requires PostgreSQL")
    stop = threading.Event()
    handlers = {}
    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            handlers[sig] = signal.getsignal(sig)
            signal.signal(sig, lambda _sig, _frame: stop.set())
        while not stop.is_set():
            config = load_config(args.config)
            failed = False
            if args.verify_current:
                for entry in config["mirrors"]:
                    if args.mirror and args.mirror != entry["name"]:
                        continue
                    directory = Path(args.root) / safe_name(entry["name"])
                    pointer = directory / "CURRENT"
                    if pointer.is_symlink() or not pointer.is_file():
                        raise MirrorError("Missing safe CURRENT pointer")
                    snapshot_name = pointer.read_text().strip()
                    if not re.fullmatch(r"snapshot-[0-9a-f]{32}", snapshot_name):
                        raise MirrorError("Invalid snapshot pointer")
                    inventory_path = directory / ("inventory-" + snapshot_name[9:] + ".json")
                    if inventory_path.is_symlink():
                        raise MirrorError("Unsafe inventory")
                    report = verify_snapshot(directory / snapshot_name, json.loads(inventory_path.read_text()))
                    print(json.dumps({"mirror": entry["name"], **report}))
                return 0
            if args.status:
                for entry in config["mirrors"]:
                    if not args.mirror or args.mirror == entry["name"]:
                        print(json.dumps(mirror_status(args.root, entry["name"])))
                return 0
            for entry in config["mirrors"]:
                if args.mirror and entry["name"] != args.mirror:
                    continue
                last_success = mirror_status(args.root, entry["name"]).get("last_success")
                if (
                    not args.once
                    and isinstance(last_success, (int, float))
                    and time.time() - last_success < entry.get("interval_seconds", 86400)
                ):
                    continue
                try:
                    print(
                        json.dumps(
                            run_mirror(
                                entry,
                                args.root,
                                dry_run=args.dry_run,
                                **(
                                    {
                                        "fencing_engine": recovery_fence_engine,
                                        "fencing_resource": recovery_fence_resource,
                                    }
                                    if recovery_fence_engine is not None
                                    else {}
                                ),
                            )
                        )
                    )
                except Exception as exc:
                    # Do not log source URLs or credential material.
                    print(json.dumps({"mirror": entry["name"], "status": "error", "error_type": type(exc).__name__}))
                    failed = True
            if args.once:
                return 1 if failed else 0
            stop.wait(60)

    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    raise SystemExit(main())
