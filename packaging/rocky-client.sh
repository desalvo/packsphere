#!/usr/bin/env bash
# Offline, disposable DNF client. No host paths other than the read-only lab inputs.
set -euo pipefail
test -e /.dockerenv
source /etc/os-release
test "$ID" = rocky
test "$VERSION_ID" = 10.2
echo "$PRETTY_NAME"
mkdir /tmp/lab-repos
cat > /tmp/lab-repos/pack.repo <<'EOF'
[packsphere-lab]
name=PackSphere offline verification
baseurl=file:///repo
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=file:///lab.asc
EOF
dnf -y --setopt=reposdir=/tmp/lab-repos install packsphere
rpm -q packsphere
echo 'Checking installed package against the RPM manifest'
rpm -V packsphere
echo 'RPM manifest verified. Checking installed files and service'
bash smoke.sh
echo 'Rocky DNF, signed metadata, signed RPM, CLI and API passed'
