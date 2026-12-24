#!/usr/bin/env bash
# Inspect a freshly built OS package with the installed app and disposable signing key.
set -euo pipefail
umask 077
scripts="$(dirname "$(realpath -e "$0")")"
pkg="$(realpath -e "${1:?path to the local package required}")"
interpreter="${2:-/opt/packsphere/venv/bin/python}"
previous=
if [[ -n "${3:-}" ]]; then
    previous="$(realpath -e "$3")"
    [[ "${pkg##*.}" == "${previous##*.}" && "${pkg##*/}" != "${previous##*/}" ]] || exit 2
fi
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
mkdir "$work/public"
gpg --batch --armor --export "$fingerprint" > "$work/public/lab.asc"
export PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES=true
export PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE="$fingerprint"
export PACKSPHERE_APT_TRUSTED_KEY_DIR="$work/public"
export PACKSPHERE_RPM_TRUSTED_KEY_DIR="$work/public"
if [[ "$format" == rpm ]]; then
    # Never mark a downloadable Actions artifact as signed with a test identity.
    sign_copy() {
        cp -- "$1" "$work/"
        rpmsign --define "_gpg_name $fingerprint" --define "__gpg /usr/bin/gpg" \
            --define "_gpg_digest_algo sha256" --addsign "$work/${1##*/}"
    }
    sign_copy "$pkg"
    pkg="$work/${pkg##*/}"
    if [[ -n "$previous" ]]; then
        sign_copy "$previous"
        previous="$work/${previous##*/}"
    fi
fi
"$interpreter" -I - "$pkg" "$format" "$fingerprint" "$previous" <<'PY'
from pathlib import Path
import sys
from packsphere.repositories import publish, verify_repository_signatures
from packsphere.signing_policy import configured_signing_policy
pkg=Path(sys.argv[1])
kind,key=sys.argv[2:4]
packages = [pkg]
if sys.argv[4]:
    packages.append(Path(sys.argv[4]))
root=Path.cwd()
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.app import account_repository_publish
from packsphere.db import Base, LedgerEvent, OutboxEvent, PendingRepositoryPublish, Tenant, User
from packsphere.publish_metering import PublishMeter
from packsphere.outbox import validate_usage_event

engine = create_engine("sqlite:///metering.db")
Base.metadata.create_all(engine)
with Session(engine) as db:
    db.add(User(id=1, username="lab", password_hash="disabled"))
    db.flush()
    db.add(Tenant(id=1, slug="lab", owner_id=1))
    db.commit()
    meter = PublishMeter(db, 1, lambda result: account_repository_publish(db, 1, result))
    result=publish(root,1,"lab",kind,"stable","lab",[(item.name,item) for item in packages],
                   gpg_fingerprint=key, meter=meter)
    generation=result["generation"]
    if result.get("metering_pending") or db.get(PendingRepositoryPublish, generation):
        raise RuntimeError("Publication accounting pending")
    event = db.scalars(select(LedgerEvent)).one()
    if (event.event_key, event.kind, event.quantity) != ("repository-publish:1:" + generation, "publish_jobs", 1):
        raise RuntimeError("Incorrect publication accounting")
    account_repository_publish(db, 1, result)
    db.commit()
with Session(engine) as db:
    db.scalars(select(LedgerEvent)).one()
    validate_usage_event(db, db.scalars(select(OutboxEvent)).one())
print(f"{kind} one ledger and outbox pair after publication and replay")
base=root/"repositories"/"1"/"lab"/kind/"stable"/"lab"
report=verify_repository_signatures(base,generation,kind,"lab",fingerprint=key,policy=configured_signing_policy())
if not report["verified"] or report["signer"]!=key:
    raise RuntimeError("Index signer mismatch")
folder=base/"generations"/generation
if kind=="apt":
    indexes=list(folder.glob("dists/lab/main/binary-*/Packages"))
    if not all(any(entry.name in item.read_text() for item in indexes) for entry in packages):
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
if [[ -n "$previous" ]]; then
    # The upgrade client gets just the signed generation and public test keys.
    docker run --rm --network none \
        --mount "type=bind,src=$(cat snapshot),dst=/repo,readonly" \
        --mount "type=bind,src=$work/public/lab.asc,dst=/lab.asc,readonly" \
        --mount "type=bind,src=$work/lab.gpg,dst=/lab.gpg,readonly" \
        --mount "type=bind,src=$scripts/upgrade-client.sh,dst=/lab/client.sh,readonly" \
        --mount "type=bind,src=$scripts/native_upgrade.py,dst=/lab/probe.py,readonly" \
        -w /lab "${PACKSPHERE_UPGRADE_IMAGE:?disposable client image}" \
        bash client.sh "$format" "$(cat "$scripts/../VERSION")" "${PACKSPHERE_OLD_REVISION:?}" "$(cat "$scripts/../REVISION")"
elif [[ "$format" == apt ]]; then
    mkdir -p lists/partial cache/archives/partial sources.d
    printf 'deb [signed-by=%s/lab.gpg] file:%s lab main\n' "$work" "$(cat snapshot)" >sources.list
    opts=(-o Dir::Etc::sourcelist="$work/sources.list" -o Dir::Etc::sourceparts="$work/sources.d"
          -o Dir::State::lists="$work/lists" -o Dir::Cache="$work/cache" -o Acquire::Languages=none)
    apt-get "${opts[@]}" update
    apt-cache "${opts[@]}" show packsphere > package-info
    grep -Fx 'Package: packsphere' package-info
    apt-get "${opts[@]}" download packsphere
    cmp -- "$pkg" packsphere*.deb
else
    primary="$(cat primary)"
    case "$primary" in
      *.gz) gzip -dc -- "$primary" > packages.xml ;;
      *.zst) zstd -dc -- "$primary" > packages.xml ;;
      *.xz) xz -dc -- "$primary" > packages.xml ;;
      *) echo 'Unexpected metadata encoding' >&2; exit 1 ;;
    esac
    grep -Fq -- "$(basename "$pkg")" packages.xml
    if [[ "${PACKSPHERE_ROCKY_LAB:-0}" == 1 ]]; then
        # Only the published generation, public key and test scripts enter the client.
        docker run --rm --network none \
            --mount "type=bind,src=$(cat snapshot),dst=/repo,readonly" \
            --mount "type=bind,src=$work/public/lab.asc,dst=/lab.asc,readonly" \
            --mount "type=bind,src=$scripts/../REVISION,dst=/lab/REVISION,readonly" \
            --mount "type=bind,src=$scripts/../LICENSE,dst=/lab/LICENSE,readonly" \
            --mount "type=bind,src=$scripts/smoke.sh,dst=/lab/smoke.sh,readonly" \
            --mount "type=bind,src=$scripts/rocky-client.sh,dst=/lab/rocky-client.sh,readonly" \
            -w /lab rockylinux/rockylinux:10.2@sha256:827d37bc128288ccf160ee318bb3cb92d591164cb217e92f8bc61e3982ae1834 bash rocky-client.sh
    fi
fi

# Exercise signer overlap and retirement against real, isolated public key stores.
# The separate replacement key is generated after the signed repository probe.
if [[ -z "$previous" ]]; then
    gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
        'PackSphere replacement <rotation@example.invalid>' rsa2048 sign 1d
    next="$(gpg --batch --list-keys --with-colons rotation@example.invalid | awk -F: '$1=="fpr" && !n++ {print $10}')"
    [[ -n "$next" && "$next" != "$fingerprint" ]]
    gpg --batch --armor --export "$next" > "$work/public/replacement.asc"
    "$interpreter" -I -m packsphere.signer_rotation prepare --current "$fingerprint" --replacement "$next" --output "$work/rotation.json"
    "$interpreter" -I -m packsphere.signer_rotation verify "$work/rotation.json"
    export PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE="$fingerprint,$next"
    "$interpreter" -I -m packsphere.trust_check --format "$format"
    export PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE="$next" PACKSPHERE_REPOSITORY_SIGNERS_RETIRED="$fingerprint"
    if "$interpreter" -I -m packsphere.trust_check --format "$format"; then
        echo "Retired key accepted" >&2
        exit 1
    fi
    mv "$work/public/lab.asc" "$work/retired.asc"
    "$interpreter" -I -m packsphere.trust_check --format "$format"
fi
