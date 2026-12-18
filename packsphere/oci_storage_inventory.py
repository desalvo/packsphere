"""Consistent, symlink-safe POSIX OCI blob inventory for nested repositories."""

from __future__ import annotations

import os
import re
from pathlib import Path

_DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def blob_bytes(tenant_home: Path) -> int:
    """Count committed SHA-256 blob files under any repository depth.

    Do not follow symlink directories or files, and only accept files under
    a literal blobs/sha256 directory pair (not upload staging).
    """
    home = Path(tenant_home)
    if not home.is_dir() or home.is_symlink():
        return 0
    total = 0
    for directory, dirs, files in os.walk(home, topdown=True, followlinks=False):
        current = Path(directory)
        dirs[:] = [name for name in dirs if not (current / name).is_symlink()]
        if current.name != "sha256" or current.parent.name != "blobs":
            continue
        for name in files:
            if not _DIGEST.fullmatch(name):
                continue
            path = current / name
            if path.is_file() and not path.is_symlink():
                total += path.stat().st_size
    return total
