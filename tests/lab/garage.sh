#!/usr/bin/env bash
# Start a single, private Garage node. Pass the test command as arguments.
set -euo pipefail
umask 077
: "${1:?test command required}"
dir="$(mktemp -d)"
export GARAGE_CONFIG_FILE="$dir/garage.toml"
cat > "$GARAGE_CONFIG_FILE" <<TOML
metadata_dir = "$dir/meta"
data_dir = "$dir/data"
db_engine = "sqlite"
replication_factor = 1
rpc_bind_addr = "127.0.0.1:43901"
rpc_public_addr = "127.0.0.1:43901"
rpc_secret = "$(openssl rand -hex 32)"
[s3_api]
s3_region = "garage"
api_bind_addr = "127.0.0.1:43900"
TOML
garage server >"$dir/out" 2>&1 &
pid=$!
trap 'kill "$pid" || true; wait "$pid" || true; rm -rf "$dir"' EXIT
for n in {1..20};do
 if garage status >"$dir/status" 2>/dev/null; then break; fi
 sleep 0.3
done
if ! grep -qi 'healthy' "$dir/status"; then tail -8 "$dir/out"; exit 1;fi
id="$(garage node id -q| cut -d@ -f1)"
garage layout assign -z lab -c 1G "$id" > /dev/null
garage layout apply --version 1 > /dev/null
garage key create test > "$dir/key"
export AWS_ACCESS_KEY_ID="$(awk '/Key ID:/{print $NF}' "$dir/key")"
export AWS_SECRET_ACCESS_KEY="$(awk '/Secret key:/{print $NF}' "$dir/key")"
test -n "$AWS_SECRET_ACCESS_KEY"
export AWS_DEFAULT_REGION=garage PACKSPHERE_TEST_S3_URL=http://127.0.0.1:43900
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
for b in ps327-source ps327-target;do
 garage bucket create "$b" >/dev/null
 garage bucket allow --read --write --owner "$b" --key test >/dev/null
done
"$@"
