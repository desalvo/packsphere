#!/usr/bin/env bash
# Called only by the isolated, offline container from check-repository.sh.
set -Eeuo pipefail
trap 'echo "Upgrade probe failed on line $LINENO (${target:-setup}, ${action:-probe}, ${rev:-unknown})" >&2' ERR
test -e /.dockerenv
test -e /repo
test ! -e /etc/packsphere
test ! -e /var/lib/packsphere
source /etc/os-release
format="$1" version="$2" old="$3" new="$4"
[[ "$old" =~ ^(32[789]|33[012])$ && "$new" =~ ^[0-9]+$ && "$new" -gt "$old" ]]
case "$format:$ID:$VERSION_ID" in
  apt:ubuntu:24.04) target=ubuntu; py=/usr/bin/python3.12 ;;
  apt:debian:13) target=debian; py=/usr/bin/python3.13 ;;
  rpm:rocky:9|rpm:rocky:9.*) target=rocky9; py=/usr/bin/python3.12 ;;
  rpm:rocky:10.2) target=rocky10; py=/usr/bin/python3.12 ;;
  *) echo 'Unrecognized upgrade client' >&2; exit 1 ;;
esac
test -x "$py"
echo "Testing $PRETTY_NAME with $py"
if [[ "$format" == apt ]]; then
    # APT drops privileges for signature verification. Only public copies enter here.
    cp -a /repo /tmp/repo
    chmod -R a+rX /tmp/repo
    cp /lab.gpg /tmp/key.gpg
    chmod 644 /tmp/key.gpg
    echo 'deb [signed-by=/tmp/key.gpg] file:/tmp/repo lab main' >/tmp/sources.list
    # Minimal images can filter /usr/share/doc. Keep this package's license
    # so the integrity check covers *all* shipped files on both revisions.
    printf '%s\n' 'path-include /usr/share/doc/packsphere' 'path-include /usr/share/doc/packsphere/*' \
        >/etc/dpkg/dpkg.cfg.d/zz-packsphere
    opts=(-o Dir::Etc::sourcelist=/tmp/sources.list -o Dir::Etc::sourceparts=- -o Acquire::Languages=none)
    apt-get "${opts[@]}" update
else
    mkdir /tmp/lab-repos
    cat >/tmp/lab-repos/pack.repo <<'REPO'
[packsphere-lab]
name=PackSphere offline upgrade verification
baseurl=file:///repo
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=file:///lab.asc
REPO
fi
change() {
    local action=$1 rev=$2 expected="$version-$2" installed
    if [[ "$format" == apt ]]; then
        local flags=()
        if [[ "$action" != install ]]; then flags+=(--only-upgrade); fi
        if [[ "$action" == downgrade ]]; then flags+=(--allow-downgrades); fi
        apt-get "${opts[@]}" -y "${flags[@]}" install "packsphere=$expected"
        installed=$(dpkg-query -W -f='${Version}' packsphere)
        dpkg --verify packsphere | tee /tmp/verify
    else
        dnf -y --setopt=reposdir=/tmp/lab-repos "$action" "packsphere-$expected"
        installed=$(rpm -q --qf '%{VERSION}-%{RELEASE}' packsphere)
        rpm -V packsphere | tee /tmp/verify
    fi
    echo "Expected $expected and found $installed"
    [[ "$installed" == "$expected" ]]
    test ! -s /tmp/verify
    test -s /usr/lib/systemd/system/packsphere-storage-metering.service
    test -s /opt/packsphere/LICENSE
    if [[ "$format" == apt ]]; then cmp /usr/share/doc/packsphere/LICENSE /opt/packsphere/LICENSE; fi
    test -x /usr/bin/packsphere
    if [[ "$rev" == 327 ]]; then
        test ! -e /opt/packsphere/venv/bin/packsphere-sftp
    else
        /opt/packsphere/venv/bin/packsphere-sftp --help >/dev/null
    fi
}
probe() {
    "$py" -I /lab/probe.py check "$1" "$2" "$target" "$VERSION_ID" "$version"
}
change install "$old"
probe install "$old"
# No process is live while the database and storage are copied or switched.
cp -a /var/lib/packsphere /var/lib/checkpoint
change upgrade "$new"
probe upgrade "$new"
change downgrade "$old"
mv /var/lib/packsphere /var/lib/upgraded
mv /var/lib/checkpoint /var/lib/packsphere
probe rollback "$old"
change upgrade "$new"
probe reupgrade "$new"
