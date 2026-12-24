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
# Optional direct writer rotation on a third bucket in this disposable Garage.
if [[ "${1:-}" == "--check-rotation" ]]; then
  shift
  garage bucket create ps328-rotation >/dev/null
  garage bucket allow --read --write ps328-rotation --key test >/dev/null
  garage key create replacement >"$dir/new"
  python - "$dir/new" <<'PY'
from pathlib import Path
import os
import shutil
import subprocess
import sys
import boto3
from botocore.exceptions import ClientError

endpoint = os.environ["PACKSPHERE_TEST_S3_URL"]
if endpoint != "http://127.0.0.1:43900":
    raise RuntimeError("The rotation fixture only supports the disposable local endpoint")
target = {"Bucket": "ps328-rotation", "Key": "generation"}
old = boto3.client("s3", endpoint_url=endpoint)
old.put_object(**target, Body=b"v1")
garage = shutil.which("garage")
subprocess.run([garage, "bucket", "deny", "--write", target["Bucket"], "--key", "test"], check=True, capture_output=True)


def check_revoked():
    try:
        old.put_object(**target, Body=b"unauthorized")
    except ClientError as error:
        if error.response["ResponseMetadata"]["HTTPStatusCode"] == 403:
            return
        raise
    raise RuntimeError("The retired key could still write")


check_revoked()
if old.get_object(**target)["Body"].read() != b"v1":
    raise RuntimeError("Unexpected content after revocation")
subprocess.run([garage, "bucket", "allow", "--read", "--write", target["Bucket"], "--key", "replacement"],
               check=True, capture_output=True)
fields = Path(sys.argv[1]).read_text().splitlines()


def value(name):
    return next(line.split(":", 1)[1].strip() for line in fields if line.strip().startswith(name))


new = boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=value("Key ID:"),
                   aws_secret_access_key=value("Secret key:"))
new.put_object(**target, Body=b"v2")
check_revoked()
if new.get_object(**target)["Body"].read() != b"v2":
    raise RuntimeError("Unexpected content after key rotation")
print("Direct S3 writes denied twice with HTTP 403, replacement verified")
PY
fi
"$@"
