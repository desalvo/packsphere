#!/usr/bin/env bash
# Only run in an ephemeral CI runner after installing the freshly built package.
set -euo pipefail
revision="$(cat REVISION)"
sandbox="$(mktemp -d)"
cd "$sandbox"
test -s /usr/share/doc/packsphere/LICENSE
test -x /usr/bin/packsphere
test -e /opt/packsphere/migrations/0013_storage_integration.sql
/opt/packsphere/venv/bin/packsphere-storage-metering-worker --help >/dev/null
export PACKSPHERE_JWT_SECRET="$(openssl rand -hex 32)" PACKSPHERE_PORT=18473
/usr/bin/packsphere > "$sandbox/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true; rm -rf "$sandbox"' EXIT
for n in {1..30}; do
    if curl -fsS http://127.0.0.1:18473/readyz >/dev/null 2>&1; then
        curl -fsS http://127.0.0.1:18473/healthz | python3 -c 'import json,sys; v=json.load(sys.stdin); sys.exit(0 if v["revision"]==sys.argv[1] else 1)' "$revision"
        exit 0
    fi
    sleep 1
done
cat "$sandbox/server.log"
exit 1
