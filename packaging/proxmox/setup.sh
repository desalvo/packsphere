#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
test "$(dpkg --print-architecture)" = amd64
test "$(dpkg-deb -f /tmp/packsphere.deb Version)" = 0.1.0-333
apt-get update -o Acquire::Retries=3
apt-get install -y --no-install-recommends /tmp/packsphere.deb systemd-sysv dbus libpam-systemd \
  ifupdown dhcpcd-base iproute2 iputils-ping netbase procps ca-certificates openssl nginx curl \
  postgresql-client rsync openssh-client gnupg apt-utils dpkg-dev rpm createrepo-c
/opt/packsphere/venv/bin/python -m pip check
useradd --system --user-group --home-dir /var/lib/packsphere --shell /usr/sbin/nologin packsphere
install -d -m 0750 -o packsphere -g packsphere /var/lib/packsphere
install -d -m 0700 /etc/packsphere
install -m 0755 /tmp/lxc/first-boot.sh /usr/local/sbin/packsphere-init
install -m 0644 /tmp/lxc/*.service /etc/systemd/system/
rm -f /etc/nginx/sites-enabled/default
install -m 0644 /tmp/lxc/nginx.conf /etc/nginx/conf.d/packsphere.conf
mkdir -p /etc/systemd/system/nginx.service.d
printf '[Unit]\nRequires=packsphere-init.service\nAfter=packsphere-init.service\n' >/etc/systemd/system/nginx.service.d/packsphere.conf
printf 'auto lo\niface lo inet loopback\n' >/etc/network/interfaces
systemctl enable packsphere.service packsphere-task@queue.service packsphere-task@worker.service nginx.service networking.service
systemctl set-default multi-user.target
passwd -l root
# Proxmox supplies networking, hostname, DNS and console access.
rm -f /usr/sbin/policy-rc.d /etc/apt/apt.conf.d/docker-* /var/lib/dbus/machine-id /var/lib/systemd/random-seed
ln -s /etc/machine-id /var/lib/dbus/machine-id
: >/etc/machine-id
apt-get clean
rm -rf /var/lib/apt/lists/* /var/cache/apt/*.bin /root/.cache
find /var/log -type f -exec truncate -s 0 {} +
dpkg-query -W -f='${Package} ${Version}\n' > /usr/share/doc/packsphere/lxc-packages.txt
