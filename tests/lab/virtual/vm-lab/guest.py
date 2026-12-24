"""Private initramfs for two minimal guests with independent kernel and PostgreSQL."""

import tempfile
from pathlib import Path
import stat
import subprocess
import shutil
import re
import os

HERE = Path(__file__).resolve().parent


def image(dest, kernel, pgroot, password):
    entries = {}

    def add(name, data=b"", mode=stat.S_IFDIR | 0o755):
        name = str(name).strip("/")
        if "/" in name and name.rsplit("/", 1)[0] not in entries:
            add(name.rsplit("/", 1)[0])
        entries[name] = (mode, data)

    def regular(name, p):
        p = Path(p)
        add(name, p.read_bytes(), stat.S_IFREG | (0o755 if os.access(p, os.X_OK) else 0o644))

    for directory in "bin dev etc tmp sys proc lib64 work root".split():
        add(directory)
    for name in ["init", "postgres-node"]:
        add(name, (HERE / name).read_bytes(), stat.S_IFREG | 0o755)
    for item in kernel.rglob("*"):
        if item.is_file():
            regular(item.relative_to(kernel), item)
    for name, text in {
        "etc/passwd": "root:x:0:0:root:/root:/bin/sh\npg:x:1000:1000:PG:/work:/bin/sh\n",
        "etc/group": "root:x:0:\npg:x:1000:\n",
        "etc/hosts": "127.0.0.1 localhost\n",
        "etc/nsswitch.conf": "passwd: files\ngroup: files\nhosts: files\n",
        "lab-password": password + "\n",
    }.items():
        add(name, text.encode(), stat.S_IFREG | 0o600 if name == "lab-password" else stat.S_IFREG | 0o644)
    for folder in ("share", "lib/postgresql"):
        for item in (pgroot / folder).rglob("*"):
            if item.is_file():
                regular("opt/pgserver/pginstall/" + str(item.relative_to(pgroot)), item)
    for f in [
        *(
            pgroot / "bin" / name
            for name in ("initdb", "pg_ctl", "postgres", "pg_basebackup", "pg_isready", "createdb", "psql")
        ),
        pgroot / "lib/postgresql/libpqwalreceiver.so",
    ]:
        regular("opt/pgserver/pginstall/" + str(f.relative_to(pgroot)), f)
        libraries = subprocess.check_output([shutil.which("ldd"), str(f)], text=True)  # noqa: S603 - trusted lab PostgreSQL build
        for lib in re.findall(r"(/[^\s]+) \(0x", libraries):
            target = "opt/pgserver.libs/" + Path(lib).name if "pgserver.libs/" in lib else lib
            if target.lstrip("/") not in entries:
                regular(target, lib)
    # Offline seed only. Both live servers and all transactions run inside guests.
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        seed = Path(tmp) / "seed"
        pwd = Path(tmp) / "pwd"
        pwd.write_text(password + "\n")
        subprocess.run(  # noqa: S603 - fixed PostgreSQL tool and new private data directory
            [
                str(pgroot / "bin/initdb"),
                "-D",
                str(seed),
                "--no-locale",
                "-E",
                "UTF8",
                "--auth-local=trust",
                "--auth-host=scram-sha-256",
                "-U",
                "lab",
                "--pwfile=" + str(pwd),
                "--no-sync",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        add("seed", b"", stat.S_IFDIR | 0o700)
        for f in seed.rglob("*"):
            name = "seed/" + str(f.relative_to(seed))
            if f.is_dir():
                add(name, b"", stat.S_IFDIR | 0o700)
            elif f.is_file():
                add(name, f.read_bytes(), stat.S_IFREG | 0o600)
    add("TRAILER!!!", b"", 0)
    with dest.open("xb") as archive:

        def pad(n=4):
            archive.write(b"\x00" * (-archive.tell() % n))

        for idx, (filename, (mode, data)) in enumerate(entries.items(), start=1):
            name = filename.encode() + b"\0"
            parts = (idx, mode, 0, 0, 2 if stat.S_ISDIR(mode) else 1, 1, len(data), 0, 0, 0, 0, len(name), 0)
            archive.write(b"070701" + b"".join(b"%08x" % i for i in parts))
            archive.write(name)
            pad()
            archive.write(data)
            pad()
        pad(512)
