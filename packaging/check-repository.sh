#!/usr/bin/env bash
# Inspect a freshly built OS package with the installed app and disposable signing key.
set -euo pipefail
pkg="$(realpath -e "${1:?path to the local package required}")"
interpreter="${2:-/opt/packsphere/venv/bin/python}"
case "$pkg" in
  *.deb) format=apt ;;
  *.rpm) format=rpm ;;
  *) exit 2 ;;
esac
work="$(mktemp -d)"
cd "$work"
export GNUPGHOME="$work/gnupg"
mkdir -m 700 "$GNUPGHOME"
trap 'gpgconf --kill gpg-agent || true; rm -rf "$work"' EXIT
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'PackSphere local CI <lab@example.invalid>' rsa2048 sign 1d
fingerprint="$(gpg --batch --list-secret-keys --with-colons | awk -F: '$1=="fpr" && !n++ {print $10}')"
test -n "$fingerprint"
gpg --batch --export "$fingerprint" > "$work/lab.gpg"
"$interpreter" -I - "$pkg" "$format" "$fingerprint" <<'PY'
from pathlib import Path
import sys
from packsphere.repositories import publish, verify_repository_signatures
pkg=Path(sys.argv[1])
kind,key=sys.argv[2:]
root=Path.cwd()
result=publish(root,1,"lab",kind,"stable","lab",[(pkg.name,pkg)],gpg_fingerprint=key)
generation=result["generation"]
base=root/"repositories"/"1"/"lab"/kind/"stable"/"lab"
report=verify_repository_signatures(base,generation,kind,"lab",fingerprint=key)
if not report["verified"] or report["signer"]!=key:
    raise RuntimeError("Index signer mismatch")
folder=base/"generations"/generation
if kind=="apt":
    indexes=list(folder.glob("dists/lab/main/binary-*/Packages"))
    if not indexes or not any(pkg.name in item.read_text() for item in indexes):
        raise RuntimeError("DEB missing from generated index")
else:
    from defusedxml import ElementTree
    # Only the repository metadata just produced by createrepo_c is read.
    manifest=ElementTree.parse(folder/"repodata"/"repomd.xml")
    rel=manifest.find(".//{*}data[@type='primary']/{*}location").attrib["href"]
    primary = (folder/rel).resolve(strict=True)
    if not primary.is_relative_to(folder/"repodata"):
        raise RuntimeError("Unexpected RPM metadata location")
    (root/"primary").write_text(str(primary))
(root/"snapshot").write_text(str(folder))
print(f"{kind} package indexed and repository metadata signature verified")
PY
if [[ "$format" == apt ]]; then
    mkdir -p lists/partial cache/archives/partial sources.d
    printf 'deb [signed-by=%s/lab.gpg] file:%s lab main\n' "$work" "$(cat snapshot)" >sources.list
    opts=(-o Dir::Etc::sourcelist="$work/sources.list" -o Dir::Etc::sourceparts="$work/sources.d"
          -o Dir::State::lists="$work/lists" -o Dir::Cache="$work/cache" -o Acquire::Languages=none)
    apt-get "${opts[@]}" update
    apt-cache "${opts[@]}" show packsphere > package-info
    grep -Fx 'Package: packsphere' package-info
else
    primary="$(cat primary)"
    case "$primary" in
      *.gz) gzip -dc -- "$primary" > packages.xml ;;
      *.zst) zstd -dc -- "$primary" > packages.xml ;;
      *.xz) xz -dc -- "$primary" > packages.xml ;;
      *) echo 'Unexpected metadata encoding' >&2; exit 1 ;;
    esac
    grep -Fq -- "$(basename "$pkg")" packages.xml
fi
