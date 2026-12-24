"""Reject missing, stale or duplicated runtime content before native packaging."""

from pathlib import Path
import sys
import zipfile


def check(directory, root):
    (wheel,) = directory.glob("*.whl")
    package = root / "packsphere"
    files = [
        package / "BUILD_INFO",
        package / "REVISION",
        *package.rglob("*.py"),
        *(p for p in (package / "static").rglob("*") if p.is_file()),
    ]
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or archive.testzip() is not None:
            raise ValueError("Invalid wheel archive")
        for path in files:
            name = path.relative_to(root).as_posix()
            if name not in names or archive.read(name) != path.read_bytes():
                raise ValueError("Missing or stale wheel content " + name)
    return len(files)


if __name__ == "__main__":
    print("Verified runtime files in wheel", check(Path(sys.argv[1]), Path(__file__).resolve().parents[1]))
