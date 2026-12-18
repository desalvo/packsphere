"""End-to-end POSIX cleanup contract and deployment image consistency."""

import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

from packsphere.oci_maintenance import sweep

ROOT = Path(__file__).resolve().parents[1]


def test_maintenance_dry_run_then_purge(tmp_path):
    d = tmp_path / "oci" / "1" / "demo" / "uploads"
    d.mkdir(parents=True)
    old = d / f"{uuid.uuid4()}.part"
    new = d / f"{uuid.uuid4()}.part"
    old.write_bytes(b"old material")
    new.write_bytes(b"active material")
    past = time.time() - 100000
    os.utime(old, (past, past))
    preview = sweep(tmp_path, dry_run=True)
    assert preview["eligible"] == 1 and old.exists() and new.exists()
    actual = sweep(tmp_path, dry_run=False)
    assert actual["deleted"] == 1 and actual["reclaimed_bytes"] == len(b"old material")
    assert not old.exists() and new.exists()
    assert sweep(tmp_path, dry_run=False)["deleted"] == 0


def test_all_distributed_images_match_release():
    version = (ROOT / "VERSION").read_text().strip()
    revision = (ROOT / "REVISION").read_text().strip()
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_release.py")], cwd=ROOT, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    for file in (ROOT / "deploy").glob("*.yaml"):
        for line in file.read_text().splitlines():
            if "ghcr.io/desalvo/packsphere:" in line:
                assert f"{version}-r{revision}" in line
