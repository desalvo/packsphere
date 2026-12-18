"""Release-gate safety regressions, including optimized Python execution."""

import shutil
import subprocess
import sys
from pathlib import Path

from scripts.check_release import check

ROOT = Path(__file__).resolve().parents[1]


def _fixture(tmp_path):
    for rel in [
        "VERSION",
        "REVISION",
        ".github/workflows/ci.yml",
        "scripts/install_packsphere.py",
        "packaging/build.sh",
    ]:
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    (tmp_path / "deploy").mkdir()
    return tmp_path


def test_release_validation_is_not_removed_by_python_optimization():
    for optimized in (False, True):
        args = [sys.executable] + (["-O"] if optimized else []) + [str(ROOT / "scripts/check_release.py")]
        result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr


def test_release_validator_fails_closed_for_stale_nested_manifest(tmp_path):
    root = _fixture(tmp_path)
    (root / "deploy/nested").mkdir()
    (root / "deploy/nested/unreviewed.yaml").write_text("image: ghcr.io/desalvo/packsphere:0.1.0-r301\n")
    try:
        check(root)
    except ValueError as exc:
        assert "Stale image" in str(exc)
    else:
        raise AssertionError("Nested stale deployment image bypassed release gate")


def test_release_validator_fails_closed_for_malformed_revision(tmp_path):
    root = _fixture(tmp_path)
    (root / "REVISION").write_text("not-a-revision\n")
    try:
        check(root)
    except ValueError as exc:
        assert "Invalid revision" in str(exc)
    else:
        raise AssertionError("Malformed revision bypassed release gate")


def test_release_validator_checks_unqualified_images_and_yml(tmp_path):
    root = _fixture(tmp_path)
    (root / "deploy/old.yml").write_text("image: desalvo/packsphere:0.1.0-r301\n")
    try:
        check(root)
    except ValueError as exc:
        assert "Stale image" in str(exc)
    else:
        raise AssertionError("Unqualified Docker image bypassed the release gate")
