#!/usr/bin/env python3
"""Fail-closed release metadata validator (also effective with Python -O)."""

from pathlib import Path
import re
import ast

ROOT = Path(__file__).resolve().parents[1]
IMAGE_PATTERN = re.compile(r"(?<![A-Za-z0-9_./-])(?:ghcr\.io/)?desalvo/packsphere:(\d+\.\d+\.\d+-r\d+)")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check(root: Path = ROOT) -> str:
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    revision = (root / "REVISION").read_text(encoding="utf-8").strip()
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is not None, "Invalid version")
    require(re.fullmatch(r"[1-9][0-9]*", revision) is not None, "Invalid revision")
    release = f"{version}-r{revision}"
    channel = (root / "RELEASE_CHANNEL").read_text().strip()
    require(channel in {"early", "rc", "stable"}, "Invalid release channel")
    metadata = ast.parse((root / "packsphere/_build_revision.py").read_text())
    values = {n.targets[0].id: ast.literal_eval(n.value) for n in metadata.body if isinstance(n, ast.Assign)}
    require(values == dict(VERSION=version, REVISION=revision, RELEASE_CHANNEL=channel), "Runtime metadata mismatch")
    build = (root / "BUILD_INFO").read_text()
    require(re.fullmatch(r"[0-9]{8} PackSphere " + re.escape(release), build.strip()) is not None, "Incorrect build")
    for filename in ("BUILD_INFO", "REVISION"):
        require(
            (root / filename).read_bytes() == (root / "packsphere" / filename).read_bytes(), "Package metadata mismatch"
        )
    workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    require("steps.version.outputs.release" in workflow, "CI tag not derived from release files")
    wizard = (root / "scripts/install_packsphere.py").read_text(encoding="utf-8")
    require('"VERSION"' in wizard and '"REVISION"' in wizard, "Wizard image must track revision")
    packaging = (root / "packaging/build.sh").read_text(encoding="utf-8")
    require("$(cat REVISION)" in packaging, "OS package revision must track release")
    require(
        re.search(r"packsphere:0\.1\.0-r[0-9]+", workflow + wizard) is None,
        "Hardcoded release image in workflow or wizard",
    )
    for manifest in sorted(p for p in (root / "deploy").rglob("*") if p.is_file() and p.suffix in {".yaml", ".yml"}):
        images = IMAGE_PATTERN.findall(manifest.read_text(encoding="utf-8"))
        require(all(tag == release for tag in images), f"Stale image in {manifest.relative_to(root)}")
    return release


if __name__ == "__main__":
    try:
        print(f"Release metadata OK: {check()}")
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Release metadata INVALID: {exc}")
