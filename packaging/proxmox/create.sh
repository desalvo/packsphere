#!/bin/bash
# Run on a Proxmox node with the downloaded asset and SHA256SUMS in the current directory.
set -euo pipefail
id=${1:?Usage: bash create.sh CTID ROOTFS_STORAGE BRIDGE [TEMPLATE_STORAGE]}
storage=${2:?Missing rootfs storage}
bridge=${3:?Missing bridge}
templates=${4:-local}
[[ $id =~ ^[1-9][0-9]{2,8}$ && $storage =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ && $bridge =~ ^[A-Za-z0-9_.-]+$ && $templates =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]]
name=packsphere-0.1.0-333-debian-13-amd64.tar.zst
test "$(id -u)" = 0
command -v pct >/dev/null
command -v pvesm >/dev/null
ip link show "$bridge" >/dev/null
pvesh get /cluster/nextid --vmid "$id" >/dev/null
expected=$(awk -v file="$name" '$2 == file { print $1 }' SHA256SUMS)
[[ $expected =~ ^[0-9a-f]{64}$ ]]
printf '%s  %s\n' "$expected" "$name" | sha256sum -c -
vol="$templates:vztmpl/$name"
target=$(pvesm path "$vol")
[[ $target = /*/template/cache/"$name" || $target = /*/"$name" ]]
if [[ ! -e "$target" ]]; then
    mkdir -p "$(dirname "$target")"
    cp -n -- "$name" "$target"
fi
printf '%s  %s\n' "$expected" "$target" | sha256sum -c -
pct create "$id" "$vol" --ostype debian --arch amd64 --unprivileged 1 \
    --hostname "packsphere-$id" --rootfs "$storage:16" --cores 2 --memory 2048 --swap 512 \
    --net0 "name=eth0,bridge=$bridge,ip=dhcp" --onboot 1
pct start "$id"
for attempt in {1..90}; do
    if pct exec "$id" -- curl -kfsS --max-time 2 https://127.0.0.1/readyz >/dev/null 2>&1; then
        pct exec "$id" -- ip -4 -brief address show eth0
        pct exec "$id" -- openssl x509 -in /etc/packsphere/tls.crt -noout -fingerprint -sha256
        echo "PackSphere is ready. Read the initial admin password privately inside CT $id."
        exit 0
    fi
    sleep 2
done
echo "Check CT $id with pct exec $id -- journalctl -u packsphere -u nginx" >&2
exit 1
