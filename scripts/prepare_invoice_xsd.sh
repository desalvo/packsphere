#!/usr/bin/env bash
# Shared by every CI workflow running the full invoice tests.
set -euo pipefail
python -m pip install 'lxml>=5,<7'
base='https://raw.githubusercontent.com/devcode-it/openstamanager/10d35624f3e472fad14edc9969a454c724d5686f/plugins/exportFE/xsd'
curl -fsSL --retry 3 "$base/Schema_VFPR12_v1.2.3.xsd" -o "$RUNNER_TEMP/ordinaria.xsd"
curl -fsSL --retry 3 "$base/xmldsig-core-schema.xsd" -o "$RUNNER_TEMP/xmldsig-core-schema.xsd"
echo "1f0f2c04a7dfd9dcf23c7c1c04e5cbbf00984d9b662f4601726bcb92901d87c3  $RUNNER_TEMP/ordinaria.xsd" | sha256sum -c
echo "35cf8197da812c85e40d57891b35c94187569ed474a2dac813ce5090dafcd35c  $RUNNER_TEMP/xmldsig-core-schema.xsd" | sha256sum -c
echo "PACKSPHERE_TEST_XSD=$RUNNER_TEMP/ordinaria.xsd" >> "$GITHUB_ENV"
