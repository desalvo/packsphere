"""List Python distribution metadata from an extracted package without importing it."""

import argparse
from importlib.metadata import distributions
import json
from pathlib import Path
import re


def inventory(site):
    entries = {}
    for package in distributions(path=[str(site)]):
        meta = package.metadata
        name = re.sub(r"[-_.]+", "-", meta["Name"]).lower()
        version = meta["Version"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", name) or not re.fullmatch(r"[0-9][A-Za-z0-9.+!-]*", version):
            raise ValueError("Invalid name or version")
        if name in entries:
            raise ValueError("Duplicate distribution " + name)
        license_id = meta.get("License-Expression") or meta.get("License")
        if not license_id:
            license_id = ", ".join(
                c.split(" :: ")[-1] for c in meta.get_all("Classifier", []) if c.startswith("License ::")
            )
        if not license_id or license_id == "UNKNOWN":
            raise ValueError("Missing license metadata for " + name)
        entries[name] = dict(version=version, license=license_id, files=meta.get_all("License-File", []))
    if not {"packsphere", "fastapi", "cryptography", "psycopg", "paramiko", "boto3"} <= entries.keys():
        raise ValueError("Incomplete native runtime")
    return dict(sorted(entries.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_packages", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    packages = inventory(args.site_packages)
    args.destination.mkdir(parents=True, exist_ok=True)
    (args.destination / "licenses.json").write_text(json.dumps(packages, indent=2) + "\n")
    with (args.destination / "runtime.txt").open("w") as out:
        for name, row in packages.items():
            if name != "packsphere":
                print(name + "==" + row["version"], file=out)
