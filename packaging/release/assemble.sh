#!/bin/bash
# Keep the already audited r333 bytes. Never substitute a later rebuild for an approved checksum.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
test "$(cat VERSION)-$(cat REVISION)-$(cat RELEASE_CHANNEL)" = 0.1.0-333-stable
q=docs/validation/r333/qualification/qualification.json
test "$(jq -r .run_id "$q")" = 51722131561
original=$(jq -r .source_sha "$q")
git merge-base --is-ancestor "$original" HEAD
git diff --exit-code "$original" HEAD -- packsphere migrations pyproject.toml VERSION REVISION RELEASE_CHANNEL LICENSE packaging/build.sh
base="$RUNNER_TEMP/native"
out="$RUNNER_TEMP/assets"
mkdir -p "$out"
jq -r '(.package_sha256 + .python_package_sha256) | to_entries[] | "\(.value)  \(.key)"' "$q" >"$RUNNER_TEMP/native.sha256"
test "$(wc -l < "$RUNNER_TEMP/native.sha256")" -eq 5
(cd "$base" && sha256sum -c "$RUNNER_TEMP/native.sha256")
cp "$base"/packsphere-deb/*.deb "$out/packsphere_0.1.0-333_ubuntu24.04_amd64.deb"
cp "$base"/packsphere-debian13/*.deb "$out/packsphere_0.1.0-333_debian13_amd64.deb"
cp "$base"/packsphere-rpm/*.rpm "$base"/packsphere-python/*.whl "$base"/packsphere-python/*.tar.gz "$out/"
cp packaging/proxmox/create.sh "$out/packsphere-pct-create.sh"
cp packaging/proxmox/README.md "$out/Proxmox.md"
cp LICENSE "$out/LICENSE.txt"
cp packaging/release/NOTES.md "$out/RELEASE.md"
tar -czf "$out/packsphere-0.1.0-manuals.tar.gz" docs/PackSphere-*.pdf docs/MANUALS.md
tar -czf "$out/packsphere-0.1.0-validation.tar.gz" docs/validation/r333
git archive --format=tar.gz --prefix=packsphere-0.1.0/ -o "$out/packsphere-0.1.0-deploy.tar.gz" HEAD -- \
    deploy docker-compose.yml .env.example scripts packaging Dockerfile LICENSE migrations pyproject.toml VERSION REVISION BUILD_INFO RELEASE_CHANNEL packsphere
cp "$RUNNER_TEMP/lxc/"* "$out/"
name=packsphere-0.1.0-333-debian-13-amd64.tar.zst
jq -e --arg sha "$GITHUB_SHA" --arg digest "$(sha256sum "$out/$name" | cut -d' ' -f1)" \
    '.source_sha==$sha and .sha256==$digest and .boots==3 and .instances==2 and .unique_credentials and .https and .private_artifact_persisted' \
    "$out/lxc-test.json" >/dev/null
for arch in amd64 arm64; do
    img="packsphere-0.1.0-linux-$arch.docker.tar.zst"
    cp "$RUNNER_TEMP/$arch/$img" "$out/"
    zstd -dc "$out/$img" | docker load
    ref="packsphere:verified-$arch"
    test "$(docker image inspect "$ref" --format '{{.Id}}')" = "$(cat "$RUNNER_TEMP/$arch/$arch.id")"
    test "$(docker image inspect "$ref" --format '{{.Architecture}}')" = "$arch"
    test "$(docker image inspect "$ref" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" = "$GITHUB_SHA"
done
cp "$RUNNER_TEMP/current/qualification.json" "$out/rebuild-qualification.json"
jq -e --arg sha "$GITHUB_SHA" --arg run "$GITHUB_RUN_ID" \
    '.source_sha==$sha and .run_id==$run and .channel=="stable" and .coverage.percent>=90 and .product_completion.earned==194' \
    "$out/rebuild-qualification.json" >/dev/null
jq --arg commit "$GITHUB_SHA" \
  '{tag:"v0.1.0",release_commit:$commit,approved_build:.source_sha,run_id,package_sha256,python_package_sha256}' "$q" >"$out/provenance.json"
(cd "$out" && sha256sum * >SHA256SUMS && sha256sum -c SHA256SUMS)
