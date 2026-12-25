#!/bin/bash
set -euo pipefail
umask 077
cd /etc/packsphere
if [[ ! -e packsphere.env ]]; then
    # Never silently replace a lost key for existing tenant data.
    test ! -e /var/lib/packsphere/packsphere.db
    file=$(mktemp .env.XXXXXXXX)
    trap 'rm -f "$file"' EXIT
    {
        echo 'PACKSPHERE_HOST=127.0.0.1'
        echo 'PACKSPHERE_PORT=8000'
        echo 'PACKSPHERE_DATABASE_URL=sqlite:////var/lib/packsphere/packsphere.db'
        echo 'PACKSPHERE_STORAGE_ROOT=/var/lib/packsphere/storage'
        echo "PACKSPHERE_PUBLIC_BASE_URL=https://$(hostname)"
        echo 'PACKSPHERE_BOOTSTRAP_USER=admin'
        printf 'PACKSPHERE_JWT_SECRET='
        openssl rand -hex 48
        printf 'PACKSPHERE_BOOTSTRAP_PASSWORD='
        openssl rand -hex 24
    } >"$file"
    mv "$file" packsphere.env
fi
test -s packsphere.env
if [[ ! -e tls.crt && ! -e tls.key ]]; then
    openssl req -x509 -newkey rsa:3072 -nodes -days 365 -subj "/CN=$(hostname)" \
        -addext "subjectAltName=DNS:$(hostname)" -keyout tls.key.new -out tls.crt.new
    mv tls.key.new tls.key
    mv tls.crt.new tls.crt
fi
test -s tls.crt && test -s tls.key
chmod 600 packsphere.env tls.key
