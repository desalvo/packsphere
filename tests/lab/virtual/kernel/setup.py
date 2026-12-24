from pathlib import Path
import shutil
import re
import subprocess

root = Path("root")
(root / "bin").mkdir(parents=True, exist_ok=True)
(root / "modules").mkdir(parents=True, exist_ok=True)
b = Path("busybox-static/usr/bin/busybox")
shutil.copy2(b, root / "bin" / "busybox")
L = Path("linux-image-6.12.117+deb13-cloud-amd64")
shutil.copy2(next(L.glob("boot/vmlinuz*")), "vmlinuz")
names = {
    p.name.split(".")[0].replace("-", "_"): p for p in L.glob("**/*.ko*") if re.search(r"\.ko(\.(xz|zst|gz))?$", str(p))
}
print(len(names), "modules")
builtins = {
    p.split("/")[-1].split(".")[0].replace("-", "_")
    for p in next(L.glob("**/modules.builtin")).read_text().splitlines()
}
done = []


def add(name):
    name = name.replace("-", "_")
    if name in done:
        return
    if name in builtins:
        print("builtin", name)
        return
    path = names[name]
    if path.suffix == ".ko":
        buf = path.read_bytes()
    else:
        prog = {".xz": "xz", ".zst": "zstd", ".gz": "gzip"}[path.suffix]
        buf = subprocess.check_output([shutil.which(prog), "-dc", path])  # noqa: S603 - fixed decompressor for the pinned guest kernel
    deps = re.search(rb"\x00depends=([^\x00]*)\x00", buf)
    if not deps:
        raise ValueError(f"Unknown module format: {name}")
    ds = deps.group(1).decode().split(",")
    print(name, ds)
    for dep in ds:
        if dep:
            add(dep)
    (root / "modules" / f"{name}.ko").write_bytes(buf)
    done.append(name)


for name in ["virtio_pci", "virtio_net", "virtio_blk", "ext4"]:
    add(name)
script = root / "load-net"
script.write_text("#!/bin/busybox sh\n" + "".join(f"/bin/busybox insmod /modules/{x}.ko || exit 1\n" for x in done))
script.chmod(0o755)
