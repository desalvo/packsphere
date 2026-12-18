#!/usr/bin/env python3
"""Reconstruct byte-exact PDF manuals from Git-stored binary chunks."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "docs" / ".pdf-parts"
DEST = ROOT / "docs"


def restore(check_only=False):
    manifest = json.loads((PARTS / "manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["manuals"]:
        name = entry["filename"]
        if Path(name).name != name or not name.endswith(".pdf"):
            raise ValueError(f"Unsafe manual filename: {name}")
        output = DEST / name
        if check_only and not output.is_file():
            raise FileNotFoundError(f"Missing manual: {output}")
        temporary = None
        try:
            if not check_only:
                with tempfile.NamedTemporaryFile(
                    prefix=".pdf-restore-", suffix=".tmp", dir=DEST, delete=False
                ) as handle:
                    temporary = Path(handle.name)
                    for i in range(entry["parts"]):
                        part = PARTS / name / f"{i:03}.part"
                        if part.is_symlink() or not part.is_file():
                            raise ValueError(f"Missing/unsafe PDF part: {part}")
                        with part.open("rb") as source:
                            while chunk := source.read(1024 * 1024):
                                handle.write(chunk)
            candidate = output if check_only else temporary
            digest = hashlib.sha256()
            size = 0
            with candidate.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
                    size += len(chunk)
            if size != entry["size"] or digest.hexdigest() != entry["sha256"]:
                raise ValueError(f"PDF digest/size mismatch: {name}")
            if not check_only:
                os.replace(temporary, output)
                temporary = None
            print(f"PASS {name} sha256={digest.hexdigest()}")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify existing PDFs only")
    args = parser.parse_args()
    restore(check_only=args.check)
