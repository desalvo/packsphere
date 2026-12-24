#!/usr/bin/env bash
# Build synthetic input packages entirely in the job's temporary workspace.
set -euo pipefail
: "${RUNNER_TEMP:?Use a disposable CI runner}"
dir="$(mktemp -d "$RUNNER_TEMP/native.XXXXXXXX")"
mkdir -p "$dir/demo/DEBIAN"
printf '%s\n' 'Package: packsphere-demo' 'Version: 1.0' 'Architecture: amd64' \
   'Maintainer: Test <demo@example.invalid>' 'Description: Offline test package' >"$dir/demo/DEBIAN/control"
dpkg-deb --build --root-owner-group "$dir/demo" "$dir/demo.deb"
cat > "$dir/demo.spec" <<'SPEC'
Name: packsphere-demo
Version: 1.0
Release: 1
Summary: PackSphere registry fixture
License: EUPL-1.2
BuildArch: noarch
%description
Disposable test package
%install
mkdir -p %{buildroot}/usr/share/packsphere-demo
echo fixture > %{buildroot}/usr/share/packsphere-demo/test
%files
/usr/share/packsphere-demo/test
SPEC
rpmbuild -bb --define "_topdir $dir" "$dir/demo.spec"
cp "$dir"/RPMS/noarch/*.rpm "$dir/demo.rpm"
export PACKSPHERE_TEST_DEB="$dir/demo.deb" PACKSPHERE_TEST_RPM="$dir/demo.rpm"
exec bash tests/lab/garage.sh --check-rotation python -m pytest -q tests/test_file_lifecycle.py tests/test_registry_s3.py \
    -k "shared_digest or native_registry" --junitxml="$RUNNER_TEMP/storage.xml"
