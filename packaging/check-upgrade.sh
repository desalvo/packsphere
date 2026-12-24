#!/usr/bin/env bash
# Rebuild the pinned historical wheel. Install packages only inside fresh clients.
set -euo pipefail
format="${1:?deb or rpm}"
[[ "$format" == deb || "$format" == rpm ]] || exit 2
export PACKSPHERE_OLD_REVISION="${2:-327}"
case "$PACKSPHERE_OLD_REVISION" in
  327) baseline=4b9f8b1a80693a4c3eea8f69c7c7bcd71869e245 ;;
  328) baseline=173bb6bfefc14676329a72a602eb115b48bb3dd3 ;;
  329) baseline=b261f98049c2ce256f17a6aff7ca16327849cc67 ;;
  330) baseline=3f8cb2b630575dae75ad164b9263793e6b29141a ;;
  *) exit 2 ;;
esac
checkout=$(git rev-parse --show-toplevel)
cd "$checkout"
git merge-base --is-ancestor "$baseline" HEAD
[[ "$(git show "$baseline:REVISION")" == "$PACKSPHERE_OLD_REVISION" && "$(cat REVISION)" -gt "$PACKSPHERE_OLD_REVISION" ]]
[[ "$(git show "$baseline:VERSION")" == "$(cat VERSION)" ]]
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
old="$work/previous"
mkdir "$old"
git archive "$baseline" | tar -x -C "$old"
(
    cd "$old"
    python -m build --wheel
    PACKSPHERE_PACKAGE_PYTHON=/usr/bin/python3.12 bash packaging/build.sh "$format"
)
candidate=(dist/*."$format")
prior=("$old"/dist/*."$format")
[[ ${#candidate[@]} == 1 && ${#prior[@]} == 1 ]]
run_client() {
    local image="$1" key="$2"
    shift 2
    PACKSPHERE_UPGRADE_IMAGE="$image" bash packaging/check-repository.sh \
        "$1" /opt/packsphere/venv/bin/python "$2" | tee "$work/$key.log"
}
if [[ "$format" == rpm ]]; then
    run_client rockylinux/rockylinux:10.2@sha256:827d37bc128288ccf160ee318bb3cb92d591164cb217e92f8bc61e3982ae1834 \
        rocky10 "${candidate[0]}" "${prior[0]}"
    rocky9=$(docker build -q - <<'DOCKER'
FROM rockylinux/rockylinux:9
RUN dnf install -y python3.12 && dnf clean all
DOCKER
    )
    run_client "$rocky9" rocky9 "${candidate[0]}" "${prior[0]}"
else
    ubuntu=$(docker build -q - <<'DOCKER'
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends python3 gpgv && rm -rf /var/lib/apt/lists/*
DOCKER
    )
    run_client "$ubuntu" ubuntu "${candidate[0]}" "${prior[0]}"
    debian=$(docker build -q - <<'DOCKER'
FROM debian:13-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv ca-certificates gpgv && rm -rf /var/lib/apt/lists/*
DOCKER
    )
    # Repackage both original wheels for Debian's 3.13 ABI. Keep the 3.12 DEB separate.
    for source in "$old" "$checkout"; do
        revision=$(cat "$source/REVISION")
        dest="$work/r$revision"
        mkdir -p "$dest/dist"
        if [[ "$source" == "$checkout" && "$PACKSPHERE_OLD_REVISION" -gt 327 && -s "${RUNNER_TEMP:?}/packsphere-debian13.deb" ]]; then
            cp "$RUNNER_TEMP/packsphere-debian13.deb" "$dest/dist/${candidate[0]##*/}"
            continue
        fi
        cp "$source"/dist/*.whl "$dest/dist/"
        cp -R "$source"/{VERSION,REVISION,LICENSE,pyproject.toml,packaging,scripts,migrations} "$dest/"
        (cd "$dest" && PACKSPHERE_DEBIAN_BUILD_IMAGE="$debian" bash "$checkout/packaging/build.sh" deb)
    done
    run_client "$debian" debian "$work/r$(cat REVISION)"/dist/*.deb "$work/r$PACKSPHERE_OLD_REVISION"/dist/*.deb
    cp "$work/r$(cat REVISION)"/dist/*.deb "${RUNNER_TEMP:?}/packsphere-debian13.deb"
fi
export PACKSPHERE_TEST_PACKAGE="${candidate[0]}"
python packaging/native_upgrade.py report "$format" "$work" "$baseline" "$(git rev-parse HEAD)" "$(cat REVISION)" \
    "${RUNNER_TEMP:?}/packsphere-upgrade-$format-r$PACKSPHERE_OLD_REVISION.json" "$PACKSPHERE_OLD_REVISION"
