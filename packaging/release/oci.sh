#!/bin/bash
set -euo pipefail
arch="${1:?architecture}"
test "$(docker version --format '{{.Server.Arch}}')" = "$arch"
image=packsphere:verified-$arch
docker build --pull --label "org.opencontainers.image.source=https://github.com/$GITHUB_REPOSITORY" \
    --label "org.opencontainers.image.revision=$GITHUB_SHA" --label org.opencontainers.image.version=0.1.0 \
    --label org.opencontainers.image.licenses=EUPL-1.2 -t "$image" .
docker run --rm --entrypoint sh "$image" -ec '
   for command in pg_dump pg_restore rsync scp gpg apt-ftparchive dpkg-deb dpkg-scanpackages rpm rpmkeys createrepo_c packsphere packsphere-sftp; do
      command -v "$command" >/dev/null
   done
   python -m pip check
   python -c "import boto3, packsphere, paramiko"
'
export PACKSPHERE_JWT_SECRET
PACKSPHERE_JWT_SECRET=$(openssl rand -hex 48)
# The CLI defaults to a relative SQLite URL. Use the writable application volume.
ct=$(docker run -d -e PACKSPHERE_JWT_SECRET -e PACKSPHERE_DATABASE_URL=sqlite:////var/lib/packsphere/packsphere.db \
    -p 127.0.0.1::8000 "$image")
trap 'docker rm -fv "$ct" >/dev/null' EXIT
port=$(docker port "$ct" 8000/tcp | cut -d: -f2)
curl -fsS --retry 30 --retry-connrefused --retry-all-errors --retry-delay 1 "http://127.0.0.1:$port/readyz"
curl -fsS "http://127.0.0.1:$port/api/info" | jq -e '.release_channel == "stable"' >/dev/null
mkdir -p "$RUNNER_TEMP/oci"
docker save "$image" | zstd -T2 -6 -o "$RUNNER_TEMP/oci/packsphere-0.1.0-linux-$arch.docker.tar.zst"
docker inspect --type=image "$image" --format '{{.Id}}' >"$RUNNER_TEMP/oci/$arch.id"
