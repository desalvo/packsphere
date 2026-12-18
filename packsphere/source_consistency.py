"""Bounded, symlink-safe local witness for coordinated offline backup.

This only witnesses files; an external cross-node write barrier is still required.
"""

from __future__ import annotations
import hashlib
import os
import stat
from pathlib import Path


class SourceConsistencyError(RuntimeError):
    pass


def inventory(database_file, artifact_root, *, max_files=100000, max_bytes=100 * 1024**3):
    """Hash regular files using directory descriptors; reject unsafe entries and mutations."""
    if max_files < 1 or max_bytes < 0:
        raise SourceConsistencyError("Invalid source witness limits")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    directory_flags = flags | getattr(os, "O_DIRECTORY", 0)
    entries = []
    total = 0
    count = 0

    def read_file(fd, label):
        nonlocal count, total
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise SourceConsistencyError(f"Not a regular source file: {label}")
        count += 1
        total += before.st_size
        if count > max_files:
            raise SourceConsistencyError("Source files exceed capture witness limit")
        if total > max_bytes:
            raise SourceConsistencyError("Source bytes exceed capture witness limit")
        h = hashlib.sha256()
        while True:
            data = os.read(fd, 1024 * 1024)
            if not data:
                break
            h.update(data)
        after = os.fstat(fd)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if identity(before) != identity(after):
            raise SourceConsistencyError(f"Source changed during witness: {label}")
        entries.append((label, before.st_size, h.hexdigest()))

    db_fd = os.open(database_file, flags | getattr(os, "O_NONBLOCK", 0))
    try:
        read_file(db_fd, "DATABASE")
    finally:
        os.close(db_fd)

    def scan(directory_fd, relative):
        start = os.fstat(directory_fd)
        if not stat.S_ISDIR(start.st_mode):
            raise SourceConsistencyError("Artifact root must be a directory")
        # Sort before walking to ensure consistent ordering even on unusual filesystems.
        for name in sorted(os.listdir(directory_fd)):
            if name in (".", ".."):
                continue
            label = "/".join((*relative, name))
            try:
                entry_fd = os.open(name, flags | getattr(os, "O_NONBLOCK", 0), dir_fd=directory_fd)
            except OSError as exc:
                raise SourceConsistencyError(f"Unsafe source entry: {label}") from exc
            try:
                mode = os.fstat(entry_fd).st_mode
                if stat.S_ISDIR(mode):
                    scan(entry_fd, (*relative, name))
                elif stat.S_ISREG(mode):
                    read_file(entry_fd, "ARTIFACT/" + label)
                else:
                    raise SourceConsistencyError(f"Special source entry: {label}")
            finally:
                os.close(entry_fd)
        end = os.fstat(directory_fd)
        if (start.st_dev, start.st_ino, start.st_mtime_ns, start.st_ctime_ns) != (
            end.st_dev,
            end.st_ino,
            end.st_mtime_ns,
            end.st_ctime_ns,
        ):
            raise SourceConsistencyError("Source directory changed during witness")

    try:
        root_fd = os.open(artifact_root, directory_flags)
    except OSError as exc:
        raise SourceConsistencyError("Artifact root is not a safe directory") from exc
    try:
        scan(root_fd, ())
    finally:
        os.close(root_fd)
    return sorted(entries)
