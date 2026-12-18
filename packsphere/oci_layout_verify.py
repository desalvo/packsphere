"""Standalone, read-only OCI image-layout verification for CI and operators."""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
import os
import stat
from .oci_mirror_import import plan_oci_import, ImportErrorOCI


def verify(layout, tag="latest"):
    """Verify reachable descriptors and return machine-readable metadata.

    No registry connection, credential read or modification of the layout is performed.
    """
    plan = plan_oci_import(Path(layout), tag=tag)
    return {
        "valid": True,
        "root_digest": plan["root"]["digest"],
        "manifests": len(plan["manifests"]),
        "blobs": len(plan["blobs"]),
        "blob_bytes": sum(d["size"] for d in plan["blobs"]),
        "tag": tag,
    }


def verify_batch(directory, tag="latest", max_layouts=100):
    """Bounded, deterministic verification of direct child OCI layouts."""
    if type(max_layouts) is not int or not 1 <= max_layouts <= 1000:
        raise ValueError("Invalid maximum layout count")
    root = Path(directory)
    root_info = root.lstat()
    if not stat.S_ISDIR(root_info.st_mode) or root.is_symlink():
        raise ValueError("Batch root must be a directory, not a symlink")
    names = []
    identity = (root_info.st_dev, root_info.st_ino)
    with os.scandir(root) as entries:
        for entry in entries:
            if entry.is_symlink():
                raise ValueError("Symlink in OCI batch root")
            if entry.is_dir(follow_symlinks=False):
                names.append(entry.name)
                if len(names) > max_layouts:
                    raise ValueError("OCI batch layout count exceeds limit")
            elif entry.name not in (".DS_Store",):
                raise ValueError("Unexpected file in OCI batch root")
    if not names:
        raise ValueError("No OCI layouts to verify")
    results = []
    for name in sorted(names):
        try:
            current_root = root.lstat()
            if not stat.S_ISDIR(current_root.st_mode) or (current_root.st_dev, current_root.st_ino) != identity:
                raise ValueError("OCI batch root replaced during verification")
            child = root / name
            before = child.lstat()
            if not stat.S_ISDIR(before.st_mode):
                raise ValueError("OCI layout directory replaced")
            result = verify(child, tag)
            after = child.lstat()
            current_root = root.lstat()
            if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino) or not stat.S_ISDIR(after.st_mode):
                raise ValueError("OCI layout directory replaced during verification")
            if (current_root.st_dev, current_root.st_ino) != identity or not stat.S_ISDIR(current_root.st_mode):
                raise ValueError("OCI batch root replaced during verification")
            results.append({"name": name, **result})
        except (ImportErrorOCI, OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            results.append({"name": name, "valid": False, "error": str(exc)})
    return {"valid": all(result["valid"] for result in results), "checked": len(results), "layouts": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only verification of an OCI image layout")
    parser.add_argument("layout")
    parser.add_argument("--tag", default="latest")
    parser.add_argument("--batch", action="store_true", help="Verify every direct child layout")
    parser.add_argument("--max-layouts", type=int, default=100)
    args = parser.parse_args(argv)
    try:
        result = verify_batch(args.layout, args.tag, args.max_layouts) if args.batch else verify(args.layout, args.tag)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["valid"] else 1
    except (ImportErrorOCI, OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
