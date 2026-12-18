"""Offline, verified POSIX artifact snapshot and safe restore.

NOT a coordinated database snapshot: quiesce publishers and snapshot the DB separately.
"""

from __future__ import annotations
import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile
import tempfile

CHUNK = 1024 * 1024


def _hash_file(path: Path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _inventory(root: Path):
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Source must be a regular directory, not a symlink")
    entries = []
    for base, dirs, files in os.walk(root, followlinks=False):
        for item in dirs:
            p = Path(base) / item
            if p.is_symlink():
                raise ValueError("Symlink directory refused")
        for item in files:
            p = Path(base) / item
            s = p.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
                raise ValueError("Nonregular or hardlinked artifact refused")
            rel = p.relative_to(root).as_posix()
            entries.append({"path": rel, "size": s.st_size, "sha256": _hash_file(p)})
    return sorted(entries, key=lambda e: e["path"])


def create_snapshot(source: str | Path, destination: str | Path):
    source = Path(source).absolute()
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Snapshot already exists")
    if destination.parent.is_symlink() or not destination.parent.is_dir():
        raise ValueError("Invalid destination parent")
    if destination == source or source in destination.parents:
        raise ValueError("Snapshot must be outside source")
    manifest = {"format": "packsphere-posix-artifacts-v1", "entries": _inventory(source)}
    fd, temp = tempfile.mkstemp(dir=destination.parent, prefix=".packsphere-artifacts-", suffix=".tar")
    try:
        with os.fdopen(fd, "wb") as sink:
            os.fchmod(sink.fileno(), 0o600)
            with tarfile.open(fileobj=sink, mode="w") as tar:
                data = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
                import io

                meta = tarfile.TarInfo("MANIFEST.json")
                meta.size = len(data)
                meta.mode = 0o600
                tar.addfile(meta, io.BytesIO(data))
                for entry in manifest["entries"]:
                    p = source / entry["path"]
                    s = p.lstat()
                    if (
                        not stat.S_ISREG(s.st_mode)
                        or s.st_nlink != 1
                        or s.st_size != entry["size"]
                        or _hash_file(p) != entry["sha256"]
                    ):
                        raise ValueError("Artifact changed during snapshot")
                    ti = tarfile.TarInfo("objects/" + entry["path"])
                    ti.size = s.st_size
                    ti.mode = 0o600
                    with p.open("rb") as stream:
                        tar.addfile(ti, stream)
            sink.flush()
            os.fsync(sink.fileno())
        os.link(temp, destination, follow_symlinks=False)
        _sync_dir(destination.parent)
    finally:
        Path(temp).unlink(missing_ok=True)
    return {
        "archive": str(destination),
        "files": len(manifest["entries"]),
        "bytes": sum(x["size"] for x in manifest["entries"]),
    }


def _safe_name(name):
    p = Path(name)
    return bool(
        name
        and not name.startswith("/")
        and not name.startswith("\\")
        and all(c not in ("", ".", "..") for c in p.parts)
        and "\\" not in name
        and "\x00" not in name
    )


def _read_manifest(tar):
    members = tar.getmembers()
    if not members or members[0].name != "MANIFEST.json" or not members[0].isfile():
        raise ValueError("Missing manifest")
    if members[0].size > 20 * 1024 * 1024:
        raise ValueError("Manifest too large")
    raw = tar.extractfile(members[0]).read()
    obj = json.loads(raw)
    if obj.get("format") != "packsphere-posix-artifacts-v1" or not isinstance(obj.get("entries"), list):
        raise ValueError("Unsupported manifest")
    expected = {}
    for e in obj["entries"]:
        if (
            not isinstance(e, dict)
            or not isinstance(e.get("path"), str)
            or not _safe_name(e["path"])
            or not isinstance(e.get("size"), int)
            or isinstance(e["size"], bool)
            or e["size"] < 0
            or not isinstance(e.get("sha256"), str)
            or len(e["sha256"]) != 64
        ):
            raise ValueError("Invalid manifest entry")
        if e["path"] in expected:
            raise ValueError("Duplicate entry")
        expected[e["path"]] = e
    if len(members) != len(expected) + 1:
        raise ValueError("Unexpected archive members")
    seen = set()
    for m in members[1:]:
        if not m.isfile() or not m.name.startswith("objects/") or not _safe_name(m.name):
            raise ValueError("Unsafe archive member")
        rel = m.name[len("objects/") :]
        if rel in seen or rel not in expected or m.size != expected[rel]["size"]:
            raise ValueError("Unexpected or duplicate artifact member")
        seen.add(rel)
    if seen != set(expected):
        raise ValueError("Missing artifact member")
    return expected, members[1:]


def _verify_stream(tar, expected, members, root=None):
    total = 0
    for m in members:
        rel = m.name[len("objects/") :]
        e = expected[rel]
        digest = hashlib.sha256()
        size = 0
        stream = tar.extractfile(m)
        target = None
        if root is not None:
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() or target.is_symlink():
                raise FileExistsError("Conflicting path")
            target = target.open("xb")
            os.chmod(target.name, 0o600)
        try:
            while True:
                block = stream.read(CHUNK)
                if not block:
                    break
                size += len(block)
                digest.update(block)
                if target:
                    target.write(block)
            if target:
                target.flush()
                os.fsync(target.fileno())
        finally:
            if target:
                target.close()
        if size != e["size"] or digest.hexdigest() != e["sha256"]:
            raise ValueError("Artifact SHA-256 mismatch: " + rel)
        total += size
    return {"files": len(expected), "bytes": total, "verified": True}


def verify_snapshot(archive: str | Path):
    with tarfile.open(archive, "r:") as tar:
        expected, members = _read_manifest(tar)
        return _verify_stream(tar, expected, members)


def _sync_dir(directory):
    fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _rename_noreplace(source: Path, destination: Path):
    # Linux renameat2, RENAME_NOREPLACE: never replace a competing destination.
    libc = ctypes.CDLL(None, use_errno=True)
    if not hasattr(libc, "renameat2"):
        raise RuntimeError("Atomic non-overwriting directory rename requires Linux renameat2")
    code = libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1)
    if code != 0:
        err = ctypes.get_errno()
        if err == errno.EEXIST:
            raise FileExistsError("Restore destination created concurrently")
        raise OSError(err, os.strerror(err))


def restore_snapshot(archive: str | Path, destination: str | Path):
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Restore destination already exists")
    if not destination.parent.is_dir() or destination.parent.is_symlink():
        raise ValueError("Destination parent must exist")
    temp = Path(tempfile.mkdtemp(prefix=".packsphere-restore-artifacts-", dir=destination.parent))
    try:
        with tarfile.open(archive, "r:") as tar:
            expected, members = _read_manifest(tar)
            report = _verify_stream(tar, expected, members, temp)
        _rename_noreplace(temp, destination)
        _sync_dir(destination.parent)
        return {**report, "destination": str(destination), "restored": True}
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def main():
    parser = argparse.ArgumentParser(description="Verified offline POSIX artifact archive; not a coordinated DB backup")
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("create")
    p.add_argument("source")
    p.add_argument("archive")
    p = sub.add_parser("verify")
    p.add_argument("archive")
    p = sub.add_parser("restore")
    p.add_argument("archive")
    p.add_argument("destination")
    a = parser.parse_args()
    if a.action == "create":
        result = create_snapshot(a.source, a.archive)
    elif a.action == "verify":
        result = verify_snapshot(a.archive)
    else:
        result = restore_snapshot(a.archive, a.destination)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
