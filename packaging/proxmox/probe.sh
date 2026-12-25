#!/bin/bash
# Run only on a disposable Ubuntu CI host. Boot the distributed tarball, not the build image.
set -euo pipefail
archive=$(realpath -e "$1")
report="$2"
test "$GITHUB_ACTIONS" = true
# Allocate a free subordinate range for root on this ephemeral runner only.
for db in /etc/subuid /etc/subgid; do
    awk -F: '$2 < 10065536 && $2 + $3 > 10000000 {exit 1}' "$db"
done
usermod --add-subuids 10000000-10065535 --add-subgids 10000000-10065535 root
work=$(mktemp -d /var/lib/lxc/packsphere-test.XXXXXX)
ct=pslab
root="$work/$ct/rootfs"
cleanup() {
    lxc-stop -P "$work" -n "$ct" -k 2>/dev/null || true
    if mountpoint -q "$root"; then return 1; fi
    rm -rf "$work"
    # usermod refuses --del-subuids on an active root login. Delete only the lab allocation.
    sed -i '/^root:10000000:65536$/d' /etc/subuid /etc/subgid
}
trap cleanup EXIT
attach() { lxc-attach -P "$work" -n "$ct" --clear-env -- "$@"; }
unpack() {
    mkdir -p "$root"
    tar --numeric-owner -C "$root" --zstd -xf "$archive"
    test "$(stat -c '%u:%g:%a' "$root")" = 0:0:755
    test "$(stat -c '%u:%g:%a' "$root/etc/packsphere")" = 0:0:700
    test ! -s "$root/etc/machine-id"
    test ! -e "$root/etc/packsphere/packsphere.env"
    test ! -e "$root/etc/packsphere/tls.key"
    test ! -e "$root/.dockerenv"
    test -x "$root/usr/bin/packsphere"
    test -x "$root/usr/bin/python3.13"
    # Proxmox maps container IDs to a host range. Apply the same shift to each inode once.
    python3 - "$root" <<'PY'
import os, sys
from pathlib import Path
root = Path(sys.argv[1])
seen = set()
for p in [root, *root.rglob("*")]:
    s = p.lstat()
    if s.st_ino in seen:
        continue
    seen.add(s.st_ino)
    if max(s.st_uid, s.st_gid) >= 65536:
        raise SystemExit("Unmapped owner")
    os.lchown(p, 10000000 + s.st_uid, 10000000 + s.st_gid)
    if not p.is_symlink() and s.st_mode & 0o6000:
        os.chmod(p, s.st_mode & 0o7777)
PY
    cat > "$work/$ct/config" <<EOF
lxc.include = /usr/share/lxc/config/common.conf
lxc.include = /usr/share/lxc/config/userns.conf
lxc.rootfs.path = dir:$root
lxc.uts.name = packsphere
lxc.idmap = u 0 10000000 65536
lxc.idmap = g 0 10000000 65536
lxc.net.0.type = empty
lxc.init.cmd = /sbin/init
lxc.console.logfile = $work/console.log
lxc.environment = SYSTEMD_LOG_TARGET=console
lxc.apparmor.profile = generated
EOF
    chmod 755 "$work" "$work/$ct"
}
boot() {
    if ! lxc-start -d -P "$work" -n "$ct" -l INFO -o "$work/start.log"; then
        tail -80 "$work/start.log"
        exit 1
    fi
    for i in {1..75}; do
        if ! lxc-info -P "$work" -n "$ct" -sH | grep -q RUNNING; then break; fi
        if attach /usr/bin/curl -kfSs --max-time 2 https://127.0.0.1/readyz >/dev/null 2>&1 &&
           attach /usr/bin/systemctl is-active --quiet packsphere.service &&
           attach /usr/bin/systemctl is-active --quiet packsphere-task@queue.service &&
           attach /usr/bin/systemctl is-active --quiet packsphere-task@worker.service; then
            return
        fi
        sleep 1
    done
    tail -70 "$work/console.log" || true
    journalctl -k --no-pager -g 'apparmor="DENIED".*lxc-' -n 10 || true
    attach /usr/bin/curl -kfSs --max-time 3 https://127.0.0.1/readyz || true
    attach /usr/bin/systemctl --failed || true
    attach /usr/bin/journalctl --no-pager -u packsphere -u packsphere-init -u nginx -n 40 || true
    tail -40 "$work/start.log"
    exit 1
}
verify() {
    echo "Verify container ($1)"
    attach /opt/packsphere/venv/bin/python - "$1" <<'PY'
import os, sys, stat
from pathlib import Path
file = Path('/etc/packsphere/packsphere.env')
if stat.S_IMODE(file.stat().st_mode) != 0o600 or file.stat().st_uid != 0:
    raise SystemExit("Unsafe configuration")
env = dict(line.split("=", 1) for line in file.read_text().splitlines())
if not env["PACKSPHERE_PUBLIC_BASE_URL"].startswith("https://"):
    raise SystemExit("Unexpected URL")
if min(len(env[k]) for k in ("PACKSPHERE_JWT_SECRET", "PACKSPHERE_BOOTSTRAP_PASSWORD")) < 40:
    raise SystemExit("Missing instance credentials")
if not Path("/etc/machine-id").read_text().strip():
    raise SystemExit("Missing machine identity")
PY
    { sed '/^if __name__ ==/,$d' packaging/native_upgrade.py
      cat <<'PY'
env = dict(line.split("=", 1) for line in Path("/etc/packsphere/packsphere.env").read_text().splitlines())
exercise(8000, env, "333", "0.1.0", sys.argv[1] == "create")
PY
    } | attach /opt/packsphere/venv/bin/python - "$1"
}
stop() {
    lxc-stop -P "$work" -n "$ct" -t 45
    test "$(lxc-info -P "$work" -n "$ct" -sH)" = STOPPED
}
unpack
boot
verify create
cp "$root/etc/packsphere/packsphere.env" "$work/instance"
chmod 600 "$work/instance"
cp "$root/etc/machine-id" "$work/id"
cp "$root/etc/packsphere/tls.crt" "$work/cert"
stop
boot
verify read
cmp -s "$work/instance" "$root/etc/packsphere/packsphere.env"
cmp -s "$work/id" "$root/etc/machine-id"
cmp -s "$work/cert" "$root/etc/packsphere/tls.crt"
stop
mv "$root" "$work/old"
unpack
boot
verify create
for field in PACKSPHERE_JWT_SECRET PACKSPHERE_BOOTSTRAP_PASSWORD; do
    if cmp -s <(grep "^$field=" "$work/instance") <(grep "^$field=" "$root/etc/packsphere/packsphere.env"); then exit 1; fi
done
if cmp -s "$work/id" "$root/etc/machine-id" || cmp -s "$work/cert" "$root/etc/packsphere/tls.crt"; then exit 1; fi
stop
jq -n --arg hash "$(sha256sum "$archive" | cut -d' ' -f1)" --arg source "$GITHUB_SHA" \
    '{source_sha:$source,sha256:$hash,lab:"unprivileged LXC, Ubuntu host",boots:3,instances:2,https:true,private_artifact_persisted:true,unique_credentials:true}' >"$report"
cat "$report"
