#!/bin/bash
# One trial in a new, private directory. No test fixture is copied into it.
set -euo pipefail
umask 077
[[ $# == 2 && ( "$1" == fence || "$1" == crash ) ]] || { echo 'Usage: bash run.sh fence|crash NEW_DIRECTORY' >&2; exit 2; }
[[ "$EUID" != 0 && "$(uname -m)" == x86_64 ]] || { echo 'Use a non-root account on x86_64' >&2; exit 1; }
for cmd in dpkg-deb curl cc python xz zstd git ldd qemu-system-x86_64; do command -v "$cmd" >/dev/null; done
lab=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$lab" rev-parse --show-toplevel)
export PYTHONPATH="$repo"
LAB_SOURCE_SHA=$(git -C "$repo" rev-parse HEAD)
export LAB_SOURCE_SHA
if [[ -n "${GITHUB_SHA:-}" ]]; then
  [[ "$LAB_SOURCE_SHA" == "$GITHUB_SHA" ]]
  git -C "$repo" diff --exit-code HEAD -- packsphere tests/lab/virtual
fi
mkdir -- "$2"
out=$(cd "$2" && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cp -R "$lab/kernel" "$lab/vm-lab" "$work/"
cd "$work"
pg=$(python -c 'from importlib.metadata import distribution; print(distribution("pgserver").locate_file("").resolve())')
ln -s "$pg" localpg
qemu-system-x86_64 --version
(
  cd kernel
  python fetch.py
  python setup.py
  cc -std=c11 -O2 -Wall -Wextra -Werror -static -s -o root/direct direct.c
)
python -u vm-lab/run.py --run "$1" > "$work/report.tmp"
mv "$work/report.tmp" "$out/$1.json"
cat "$out/$1.json"
