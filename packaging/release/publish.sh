#!/bin/bash
# Called only by the owner-approved, success-gated job for the first stable release.
set -euo pipefail
test "$GITHUB_REPOSITORY" = desalvo/packsphere
test "$GITHUB_REF" = refs/heads/main
test "$GITHUB_ACTOR" = desalvo
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
tag=v0.1.0
repo=ghcr.io/desalvo/packsphere
out="$RUNNER_TEMP/assets"
check_ref() {
    test "$(gh api repos/{owner}/{repo}/git/ref/heads/main --jq .object.sha)" = "$GITHUB_SHA"
    refs=$(gh api repos/{owner}/{repo}/git/matching-refs/tags/v0.1.0)
    jq -e 'all(.[]; .ref != "refs/tags/v0.1.0")' <<<"$refs" >/dev/null
}
check_ref
(cd "$out" && sha256sum -c SHA256SUMS)
existing=$(gh api repos/{owner}/{repo}/releases --paginate --jq '.[] | select(.tag_name=="v0.1.0") | .id')
test -z "$existing" || { echo "Existing release or draft. Refusing to replace it."; exit 1; }
# Use immutable, qualified single-platform payloads to assemble the manifest list.
for arch in amd64 arm64; do
    docker tag "packsphere:verified-$arch" "$repo:0.1.0-$arch"
    docker push "$repo:0.1.0-$arch"
done
docker buildx imagetools create --tag "$repo:0.1.0" --tag "$repo:0.1.0-r333" "$repo:0.1.0-amd64" "$repo:0.1.0-arm64"
docker buildx imagetools inspect "$repo:0.1.0" --raw >"$out/oci-index.json"
jq -e '[.manifests[].platform | select(.os=="linux") | .architecture] | sort == ["amd64","arm64"]' "$out/oci-index.json" >/dev/null
digest=$(docker buildx imagetools inspect "$repo:0.1.0" | awk '/^Digest:/ {print $2; exit}')
[[ $digest =~ ^sha256:[0-9a-f]{64}$ ]]
echo "$repo@$digest" >"$out/oci-image.txt"
(cd "$out" && rm SHA256SUMS && sha256sum * >SHA256SUMS && sha256sum -c SHA256SUMS)
notes="$RUNNER_TEMP/notes.md"
cp packaging/release/NOTES.md "$notes"
printf '\n[CI](https://github.com/%s/actions/runs/%s) · [Source](https://github.com/%s/commit/%s)\n\n' "$GITHUB_REPOSITORY" "$GITHUB_RUN_ID" "$GITHUB_REPOSITORY" "$GITHUB_SHA" >>"$notes"
printf 'OCI digest   `%s`\n\nSHA256SUMS   `%s`\n' "$digest" "$(sha256sum "$out/SHA256SUMS" | cut -d' ' -f1)" >>"$notes"
check_ref
gh release create "$tag" "$out"/* --target "$GITHUB_SHA" --draft --title "PackSphere 0.1.0" --notes-file "$notes"
id=$(gh api repos/{owner}/{repo}/releases --paginate --jq '.[] | select(.tag_name=="v0.1.0" and .draft==true) | .id')
[[ $id =~ ^[0-9]+$ ]]
gh api "repos/{owner}/{repo}/releases/$id/assets?per_page=100" >"$RUNNER_TEMP/files.json"
python3 - "$out" "$RUNNER_TEMP/files.json" <<'PY'
import hashlib, json, pathlib, sys
files = json.load(open(sys.argv[2]))
assets = {f.name: f for f in pathlib.Path(sys.argv[1]).iterdir()}
if len(files) != len(assets) or {a["name"] for a in files} != set(assets):
    raise SystemExit("Incomplete draft")
for a in files:
    f = assets[a["name"]]
    with f.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if a["state"] != "uploaded" or a["size"] != f.stat().st_size or a["digest"] != "sha256:" + digest:
        raise SystemExit("Draft checksum mismatch for " + f.name)
print("All draft files verified", len(files))
PY
check_ref
annotated=$(gh api -X POST repos/{owner}/{repo}/git/tags -f tag="$tag" -f message="PackSphere 0.1.0" -f type=commit -f object="$GITHUB_SHA" --jq .sha)
gh api -X POST repos/{owner}/{repo}/git/refs -f ref="refs/tags/$tag" -f sha="$annotated" --silent
test "$(gh api "repos/{owner}/{repo}/git/tags/$annotated" --jq .object.sha)" = "$GITHUB_SHA"
gh api -X PATCH "repos/{owner}/{repo}/releases/$id" -F draft=false -F prerelease=false -f make_latest=true --jq .html_url
docker buildx imagetools create --tag "$repo:latest" "$repo@$digest"
for version in latest 0.1.0 0.1.0-r333; do
    docker buildx imagetools inspect "$repo:$version" --raw | jq -S '.manifests' | diff -u <(jq -S '.manifests' "$out/oci-index.json") -
done
echo "Verified $tag at $GITHUB_SHA, $repo@$digest" >>"$GITHUB_STEP_SUMMARY"

# Probe public access separately from the authenticated push. Never log the registry token.
anonymous=$(curl -fsS 'https://ghcr.io/token?service=ghcr.io&scope=repository:desalvo/packsphere:pull' | jq -er .token) || anonymous=
if [[ -n "$anonymous" ]] && curl -fsSI -H "Authorization: Bearer $anonymous" \
    -H 'Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json' \
    "https://ghcr.io/v2/desalvo/packsphere/manifests/0.1.0" | grep -Fiq "docker-content-digest: $digest"; then
    echo "Anonymous GHCR digest verified"
else
    echo "Anonymous GHCR access not confirmed. Check package visibility."
fi
