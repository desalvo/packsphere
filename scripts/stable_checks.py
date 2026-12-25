"""Reproducible coverage totals and Python archives for the stable qualification."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import tarfile


def coverage(totals):
    counts = {}
    for kind in ("lines", "branches"):
        covered = "covered_" + kind
        total = "num_statements" if kind == "lines" else "num_branches"
        if not (type(totals[covered]) is int and type(totals[total]) is int and 0 < totals[covered] <= totals[total]):
            raise ValueError("Invalid coverage counts")
        counts[covered], counts[total] = totals[covered], totals[total]
    hits = counts["covered_lines"] + counts["covered_branches"]
    size = counts["num_statements"] + counts["num_branches"]
    if hits * 10 < size * 9:
        raise ValueError("Combined line and branch coverage below 90%")
    return {**counts, "percent": round(hits * 100 / size, 4)}


def distributions(root, source):
    directory = root / "packsphere-python"
    version = (source / "VERSION").read_text().strip()
    wheel = directory / f"packsphere-{version}-py3-none-any.whl"
    sdist = directory / f"packsphere-{version}.tar.gz"
    if set(directory.iterdir()) != {wheel, sdist} or any(p.is_symlink() or not p.is_file() for p in (wheel, sdist)):
        raise ValueError("Unexpected Python package layout")
    runpy.run_path(str(source / "scripts/check_wheel.py"))["check"](directory, source)
    with tarfile.open(sdist, "r:gz") as archive:
        members = {member.name: member for member in archive}
        if len(members) != len(archive.getmembers()):
            raise ValueError("Duplicate distribution member")
        for p in [source / "pyproject.toml", source / "LICENSE", *(source / "packsphere").rglob("*")]:
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            member = members.get(f"packsphere-{version}/" + p.relative_to(source).as_posix())
            if not member or not member.isfile() or archive.extractfile(member).read() != p.read_bytes():
                raise ValueError("Unexpected source distribution content " + str(p))
    result = {}
    for path in (wheel, sdist):
        with path.open("rb") as stream:
            result[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


if __name__ == "__main__":
    data = coverage(json.loads(Path(sys.argv[1]).read_text())["totals"])
    output = dict(source_sha=os.environ["GITHUB_SHA"], run_id=os.environ["GITHUB_RUN_ID"], totals=data)
    Path(sys.argv[2]).write_text(json.dumps(output, indent=2) + "\n")
