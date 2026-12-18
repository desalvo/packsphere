#!/usr/bin/env bash
set -euo pipefail
fmt="${1:?deb or rpm}"
[[ "$fmt" == deb || "$fmt" == rpm ]] || exit 2
rm -rf /tmp/packsphere-package
mkdir -p /tmp/packsphere-package/opt/packsphere /tmp/packsphere-package/usr/bin dist
python3 -m venv /tmp/packsphere-package/opt/packsphere/venv
/tmp/packsphere-package/opt/packsphere/venv/bin/python -m pip install --no-cache-dir dist/*.whl
cat > /tmp/packsphere-package/usr/bin/packsphere <<'EOF'
#!/bin/sh
exec /opt/packsphere/venv/bin/python -m packsphere.cli "$@"
EOF
chmod +x /tmp/packsphere-package/usr/bin/packsphere
install -Dm644 packaging/packsphere-storage-metering.service /tmp/packsphere-package/usr/lib/systemd/system/packsphere-storage-metering.service
fpm -s dir -t "$fmt" -n packsphere -v 0.1.0 --iteration "$(cat REVISION)" --license EUPL-1.2 \
  --description 'Multi-tenant artifact hosting (PackSphere)' --maintainer 'Alessandro De Salvo <braket71@gmail.com>' \
  -C /tmp/packsphere-package -p "dist/" usr opt
