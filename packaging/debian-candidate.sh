# Sourced by check-upgrade.sh under set -euo pipefail. RUNNER_TEMP is job-private.
stage_debian_candidate() {
    local head="$1" dest="$2" pkg="${RUNNER_TEMP:?}/packsphere-debian13.deb"
    local stamp="$pkg.identity"
    if [[ ! -e "$pkg" && ! -e "$stamp" ]]; then
        build_debian "$checkout" "$dest"
        cp "$dest"/dist/*.deb "$pkg"
        printf '%s\n' "$head" > "$stamp"
        sha256sum "$pkg" >> "$stamp"
    fi
    [[ -s "$pkg" && -f "$stamp" && ! -L "$pkg" && ! -L "$stamp" ]]
    { printf '%s\n' "$head"; sha256sum "$pkg"; } | cmp - "$stamp"
}
