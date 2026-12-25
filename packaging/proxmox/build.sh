#!/bin/bash
# Build from the reviewed Debian ABI, without executing the exported container.
set -euo pipefail
deb=$(realpath -e "$1")
out=$(realpath -m "$2")
mkdir -p "$out"
sha=$(sha256sum "$deb" | cut -d' ' -f1)
jq -e --arg sha "$sha" '.channel == "stable" and .package_sha256["packsphere-debian13/packsphere-debian13.deb"] == $sha' \
   docs/validation/r333/qualification/qualification.json >/dev/null
test "$(cat VERSION)-$(cat REVISION)" = 0.1.0-333
tmp=$(mktemp -d)
container=
cleanup() {
    if [[ -n "$container" ]]; then docker rm -v "$container" >/dev/null; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
cp packaging/proxmox/{Dockerfile,*.service,*.sh,nginx.conf} "$tmp/"
cp "$deb" "$tmp/packsphere.deb"
docker build --pull -t packsphere-lxc:build "$tmp"
container=$(docker create packsphere-lxc:build)
docker cp "$container:/usr/share/doc/packsphere/lxc-packages.txt" "$out/lxc-packages.txt"
docker export "$container" | zstd -T2 -6 -o "$tmp/root.tar.zst"
# Strip Docker metadata, engine-provided files and devices. Keep an empty /dev.
sudo install -d -o root -g root -m 0755 "$tmp/fs"
sudo tar --numeric-owner --zstd -C "$tmp/fs" -xf "$tmp/root.tar.zst" \
    --exclude=.dockerenv --exclude='dev/*' --exclude=etc/hosts --exclude=etc/hostname --exclude=etc/resolv.conf
sudo chown 0:0 "$tmp/fs"
sudo chmod 0755 "$tmp/fs"
sudo mkdir -p "$tmp/fs"/{dev,proc,sys,run}
printf '127.0.0.1 localhost\n::1 localhost ip6-localhost\n' | sudo tee "$tmp/fs/etc/hosts" >/dev/null
echo packsphere | sudo tee "$tmp/fs/etc/hostname" >/dev/null
sudo touch "$tmp/fs/etc/resolv.conf"
sudo test ! -s "$tmp/fs/etc/machine-id"
sudo test ! -e "$tmp/fs/etc/packsphere/packsphere.env"
sudo test ! -e "$tmp/fs/etc/packsphere/tls.key"
sudo test ! -e "$tmp/fs/var/lib/packsphere/packsphere.db"
name=packsphere-0.1.0-333-debian-13-amd64.tar.zst
sudo tar --numeric-owner -C "$tmp/fs" -cf - . | zstd -T2 -10 -o "$out/$name"
sudo rm -rf "$tmp/fs"
zstd -t "$out/$name"
