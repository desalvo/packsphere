#!/usr/bin/env bash
set -euo pipefail
fmt="${1:?deb or rpm}"
[[ "$fmt" == deb || "$fmt" == rpm ]] || exit 2
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
base="$stage/opt/packsphere"
mkdir -p "$base" "$stage/usr/bin" dist
wheels=(dist/packsphere-*.whl)
[[ ${#wheels[@]} == 1 && -f "${wheels[0]}" ]] || { echo "Expected exactly one wheel" >&2; exit 1; }
python_bin="${PACKSPHERE_PACKAGE_PYTHON:-python3}"
extras=s3
if grep -Eq '^sftp[[:space:]]*=' pyproject.toml; then extras+=,sftp; fi
if [[ -n "${PACKSPHERE_DEBIAN_BUILD_IMAGE:-}" ]]; then
  # The Debian build uses its own interpreter, glibc and bundled wheel ABI.
  [[ "$fmt" == deb && "$PACKSPHERE_DEBIAN_BUILD_IMAGE" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 2
  wheel="$(realpath -e "${wheels[0]}")"
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
    --mount "type=bind,src=$base,dst=/opt/packsphere" \
    --mount "type=bind,src=$wheel,dst=/input/$(basename "$wheel"),readonly" \
    "$PACKSPHERE_DEBIAN_BUILD_IMAGE" sh -ec '
      python3 -m venv /opt/packsphere/venv
      /opt/packsphere/venv/bin/python -m pip install --no-compile --upgrade "pip>=26.3.1,<27"
      /opt/packsphere/venv/bin/python -m pip install --no-compile "$1"
      /opt/packsphere/venv/bin/python -m pip check
    ' -- "/input/$(basename "$wheel")[$extras]"
  minor="$(sed -nE 's/^version = ([0-9]+[.][0-9]+).*/\1/p' "$base/venv/pyvenv.cfg")"
  [[ "$minor" == 3.13 ]] || exit 1
else
  minor="$("$python_bin" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  "$python_bin" -m venv "$base/venv"
  "$base/venv/bin/python" -m pip install --no-compile --upgrade "pip>=26.3.1,<27"
  "$base/venv/bin/python" -m pip install --no-compile "${wheels[0]}[$extras]"
  "$base/venv/bin/python" -m pip check
fi
# EL9 defaults to Python 3.9. Pin the launcher to the installed wheel ABI.
for name in python python3 "python$minor"; do
  ln -sfn "/usr/bin/python$minor" "$base/venv/bin/$name"
done
# Console scripts contain absolute shebangs written at install time. Relocate them
# to the final prefix and resolve the interpreter from the target OS.
rm -f "$base/venv/bin/activate"* "$base/venv/bin/Activate.ps1"
for cmd in "$base"/venv/bin/*; do
  [[ -f "$cmd" && ! -L "$cmd" ]] || continue
  sed -i "1s|^#!$base/venv/bin/|#!/opt/packsphere/venv/bin/|" "$cmd"
done
find "$base/venv" -type d -name __pycache__ -prune -exec rm -rf {} +
sed -i "s|$base|/opt/packsphere|g" "$base/venv/pyvenv.cfg"
install -Dm644 LICENSE "$stage/usr/share/doc/packsphere/LICENSE"
# Minimal RPM installs may omit /usr/share/doc. Keep the full license with the app.
install -Dm644 LICENSE "$base/LICENSE"
install -Dm644 scripts/migrate_postgres.py "$base/scripts/migrate_postgres.py"
install -d "$base/migrations"
install -m644 migrations/*.sql "$base/migrations/"
cat > "$stage/usr/bin/packsphere" <<'LAUNCHER'
#!/bin/sh
exec /opt/packsphere/venv/bin/python -m packsphere.cli "$@"
LAUNCHER
chmod +x "$stage/usr/bin/packsphere"
install -Dm644 packaging/packsphere-storage-metering.service "$stage/usr/lib/systemd/system/packsphere-storage-metering.service"
options=(--depends "python$minor")
if [[ "$fmt" == rpm ]]; then
  # On Enterprise Linux the default interpreter package is called python3.
  # Require the exact ABI used by the bundled wheels, irrespective of the package name.
  options=(--depends "/usr/bin/python$minor" --rpm-digest sha256)
fi
fpm -s dir -t "$fmt" -n packsphere -v "$(cat VERSION)" --iteration "$(cat REVISION)" --license EUPL-1.2 \
  "${options[@]}" \
  --description 'Multi-tenant artifact hosting (PackSphere)' --maintainer 'Alessandro De Salvo <braket71@gmail.com>' \
  -C "$stage" -p "dist/" usr opt
