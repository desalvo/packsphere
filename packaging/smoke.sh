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
PACKSPHERE_JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
export PACKSPHERE_JWT_SECRET PACKSPHERE_PORT=18473
/usr/bin/packsphere > "$sandbox/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true; rm -rf "$sandbox"' EXIT
if ! python3 -I - "$revision" <<'PY'
import http.client
import json
import sys
import time

def get(path):
    connection = http.client.HTTPConnection("127.0.0.1", 18473, timeout=3)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()

for attempt in range(30):
    try:
        if get("/readyz")[0] == 200:
            break
    except (OSError, http.client.HTTPException):
        pass
    time.sleep(1)
else:
    raise SystemExit("Package did not become ready")
status, body = get("/healthz")
if status != 200 or json.loads(body)["revision"] != sys.argv[1]:
    raise SystemExit("Installed revision mismatch")
print("Installed CLI and API ready on r" + sys.argv[1])
PY
then
    cat "$sandbox/server.log"
    exit 1
fi
