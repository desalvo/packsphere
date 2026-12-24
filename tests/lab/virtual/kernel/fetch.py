"""Fetch the two guest packages with pinned digests. Run in the kernel directory."""

import hashlib
from pathlib import Path
import subprocess
import shutil
import os

if os.geteuid() == 0:
    raise SystemExit("Use an unprivileged user in this private laboratory.")
packages = {
    "busybox-static": (
        "3827ed7fbd1b3928d5cb45bbe390c27862193e70",
        "b/busybox/busybox-static_1.37.0-6+b9_amd64.deb",
        "598a3fd92bdafc34cd81196b2952ad36e910e47a4ecf162f8ce5e8e262598e53",
    ),
    "linux-image-6.12.117+deb13-cloud-amd64": (
        "5118d1106bc12032a5559bf97c3e87c1a9769205",
        "l/linux-signed-amd64/linux-image-6.12.117+deb13-cloud-amd64_6.12.117-1_amd64.deb",
        "e9893e5295d0549b8852611f12a4b8b5f6cc4b8128dcc2086b9847793b904ab7",
    ),
}
for name, (snapshot, relative, expected) in packages.items():
    f = Path(name + ".deb")
    cache = os.getenv("PACKSPHERE_VM_DEBS")
    if cache and (Path(cache) / f).is_file():
        shutil.copyfile(Path(cache) / f, f)
    else:
        # The snapshot locator is only an address. Verify SHA-256 for both sources.
        for url in (
            "https://deb.debian.org/debian/pool/main/" + relative,
            "https://snapshot.debian.org/file/" + snapshot,
        ):
            proc = subprocess.run(  # noqa: S603 - fixed package locations and digests
                [shutil.which("curl"), "-fsSL", "--retry", "2", "--max-time", "120", "-o", str(f), url],
                check=False,
            )
            if proc.returncode == 0:
                break
        else:
            raise SystemExit(f"Could not download {name}")
    if hashlib.sha256(f.read_bytes()).hexdigest() != expected:
        raise SystemExit(f"Unexpected digest for {name}")
    subprocess.run([shutil.which("dpkg-deb"), "-x", str(f), name], check=True)  # noqa: S603 - hash-checked package
