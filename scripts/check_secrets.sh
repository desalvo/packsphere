#!/usr/bin/env bash
# Scan the tracked snapshot, readable manuals, and patches introduced since the cleanup.
# Logs contain only detector names and locations. Keep even redacted reports private.
set -euo pipefail
umask 077
root=$(git rev-parse --show-toplevel)
cd "$root"
base=e9d464207d625027e8302ad54677f16cab99dfa2
git merge-base --is-ancestor "$base" HEAD
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/tree" "$work/pdf"
git checkout-index -a --prefix="$work/tree/"
cd "$work"
if [[ -n "${GITLEAKS_BIN:-}" ]]; then
    scanner=$(realpath -e "$GITLEAKS_BIN")
else
    curl -fsSL --retry 3 'https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz' -o scanner.tgz
    echo '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  scanner.tgz' | sha256sum -c
    tar -xzf scanner.tgz gitleaks
    scanner="$work/gitleaks"
fi
"$scanner" version
# Run from the empty temporary directory with upstream defaults. A repository
# allowlist or inline suppression must not silently disable this gate.
# The public v0.1.0 OCI digest in ac2c6d7 follows a word sequence which
# triggers generic-api-key. Preserve the append-only history. Only accept that
# literal sentence fragment in the eight reviewed handoff locations.
cat >default.toml <<'TOML'
[extend]
useDefault = true
[[allowlists]]
description = "Published PackSphere v0.1.0 OCI index in ac2c6d7"
condition = "AND"
paths = ['''^(tree/)?(HANDOFF\.md|\.handoff/(history\.jsonl|state\.json|tasks\.json)|docs/(HANDOFF_STANDALONE\.md|DEVELOPMENT_(INVENTORY|BACKLOG|SNAPSHOT)\.json))$''']
regexTarget = "match"
regexes = ['''^access verified for sha256:9d6a80320eca69a6c5e1adefb822ce8b887aab35b2f5ff0942a89b8a2440b187\. ?$''']
TOML
: >empty.ignore
opts=(--config "$work/default.toml" --gitleaks-ignore-path "$work/empty.ignore" --redact=100
      --ignore-gitleaks-allow --no-banner --no-color --report-format json --report-path "$work/findings.json")
scan() {
    local code=0
    rm -f findings.json
    "$scanner" "$@" "${opts[@]}" || code=$?
    if ((code)); then
        if [[ -s findings.json ]]; then
            python3 - <<'PY'
import json
from pathlib import Path
for item in json.loads(Path("findings.json").read_text()):
    print("Review", repr(item["File"]), item["StartLine"], item["RuleID"], item.get("Commit", "")[:12])
PY
        fi
        exit "$code"
    fi
}
scan dir tree
for manual in tree/docs/PackSphere-*.pdf; do
    pdftotext -layout "$manual" "pdf/${manual##*/}.txt"
    test -s "pdf/${manual##*/}.txt"
done
scan dir pdf
scan git --log-opts="$base..HEAD --full-history --diff-merges=first-parent" "$root"
