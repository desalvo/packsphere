"""Offline APT/RPM publication adapters; no shell execution or untrusted argument interpolation."""

from __future__ import annotations
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import stat
import uuid
import fcntl
from .signing_policy import SigningPolicy, SigningPolicyError, configured_signing_policy
from contextlib import contextmanager, nullcontext
from .writer_fencing import coordinated_writer_lock, WriterFenceBusy

SAFE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$")
PACKAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+._~-]{0,200}\.(?:deb|rpm)$")
DEB_ARCH = re.compile(r"^Architecture:\s*(\S+)\s*$", re.MULTILINE)


class PublishError(RuntimeError):
    pass


def _run(args, cwd=None):
    if not args or args[0] not in {"apt-ftparchive", "createrepo_c", "dpkg-deb", "gpg", "rpm", "rpmkeys"}:
        raise PublishError("Unsupported repository tool")
    executable = shutil.which(args[0])
    if not executable or not os.path.isabs(executable):
        raise PublishError(f"Repository tool unavailable: {args[0]}")
    try:
        p = subprocess.run(  # noqa: S603 - resolved allowlisted tool and separate arguments, no shell
            [executable, *args[1:]], cwd=cwd, check=True, text=True, capture_output=True, timeout=300
        )
        return p.stdout
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise PublishError(f"Repository tool failed: {args[0]}: {exc}") from exc


@contextmanager
def repository_lock(base: Path):
    """Serialize writers across pods that share a POSIX-lock-compatible filesystem."""
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".publish.lock").open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def current_generation(base: Path) -> str | None:
    marker = base / "CURRENT"
    if not marker.is_file():
        return None
    value = marker.read_text().strip()
    if not re.fullmatch(r"[a-f0-9]{32}", value):
        raise PublishError("Corrupted repository pointer")
    if not (base / "generations" / value).is_dir():
        raise PublishError("Repository points to missing generation")
    return value


def activate_generation(base: Path, generation: str) -> dict:
    """Atomically activate an existing immutable generation. Caller holds repository lock."""
    if not re.fullmatch(r"[a-f0-9]{32}", generation):
        raise PublishError("Invalid generation")
    if not (base / "generations" / generation).is_dir():
        raise PublishError("Generation not found")
    previous = current_generation(base)
    if previous == generation:
        return {"current": generation, "previous": previous, "changed": False}
    marker = base / (".current-" + uuid.uuid4().hex)
    try:
        with marker.open("x") as handle:
            handle.write(generation + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(marker, base / "CURRENT")
        fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        marker.unlink(missing_ok=True)
    return {"current": generation, "previous": previous, "changed": True}


def rollback(
    root: Path, tenant_id: int, project: str, kind: str, channel: str, distribution: str, generation: str,
    *, meter=None, fencing_engine=None, fencing_resource=None,
):
    if any(not SAFE.fullmatch(v) for v in (project, kind, channel, distribution)) or kind not in ("apt", "rpm"):
        raise PublishError("Invalid repository coordinates")
    if (fencing_engine is None) != (fencing_resource is None):
        raise PublishError("Writer fencing engine and resource must be configured together")
    base = Path(root) / "repositories" / str(tenant_id) / project / kind / channel / distribution
    fence = (
        coordinated_writer_lock(fencing_engine, fencing_resource)
        if fencing_engine is not None
        else nullcontext(lambda: None)
    )
    try:
        with fence as assert_fence, repository_lock(base):
            assert_fence()
            verify_generation(base, generation)
            policy = configured_signing_policy()
            if policy is not None:
                verify_repository_signatures(base, generation, kind, distribution, policy=policy)
            if meter is not None:
                meter.prepare(base)
            assert_fence()
            return activate_generation(base, generation)
    except WriterFenceBusy as exc:
        raise PublishError("Recovery capture blocks repository rollback") from exc


def _validate_artifacts(artifacts: list[tuple[str, Path]], kind: str) -> None:
    """Reject traversal, duplicate names, symlinks and inconsistent package suffixes."""
    seen = set()
    for name, source in artifacts:
        if not PACKAGE_NAME.fullmatch(name) or not name.endswith("." + ("deb" if kind == "apt" else "rpm")):
            raise PublishError("Unsafe package filename or incompatible extension")
        if name in seen:
            raise PublishError("Duplicate package filename")
        seen.add(name)
        if source.is_symlink() or not source.is_file():
            raise PublishError("Package source must be a regular file")


def _deb_architecture(package: Path) -> str:
    control = _run(["dpkg-deb", "-f", str(package), "Architecture"]).strip()
    if control not in {"amd64", "arm64", "all"}:
        raise PublishError(f"Unsupported Debian architecture: {control}")
    return control


def verify_signature(
    signed_file: Path, signature: Path | None = None, fingerprint: str | None = None, *, gnupg_home: str | None = None
) -> dict:
    """Check a GPG detached/inline signature and optionally pin the signer fingerprint.

    GPG trust is established by the configured keyring, never by importing a key
    supplied with an untrusted artifact. Returns only on a verified signature.
    """
    if fingerprint and not re.fullmatch(r"[0-9A-Fa-f]{40,64}", fingerprint):
        raise PublishError("Invalid signing key fingerprint")
    args = ["gpg", *(["--homedir", gnupg_home] if gnupg_home else []), "--batch", "--status-fd", "1", "--verify"]
    if signature is not None:
        args.extend([str(signature), str(signed_file)])
    else:
        args.append(str(signed_file))
    output = _run(args)
    match = re.search(r"^\[GNUPG:\] VALIDSIG ([0-9A-Fa-f]{40,64})(?: |$)", output, re.MULTILINE)
    if not match:
        raise PublishError("GPG signature does not have a valid signer")
    signer = match.group(1).upper()
    if fingerprint and signer != fingerprint.upper():
        raise PublishError("Unexpected repository signing key")
    return {"verified": True, "signer": signer}


@contextmanager
def _isolated_apt_trust(policy: SigningPolicy):
    """Provide a private GnuPG home containing only administrator-approved APT keys."""
    raw = os.environ.get("PACKSPHERE_APT_TRUSTED_KEY_DIR", "")
    if not raw or not Path(raw).is_absolute():
        raise PublishError("APT signing policy requires an absolute trusted key directory")
    directory = Path(raw)
    if directory.is_symlink() or not directory.is_dir() or directory.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise PublishError("Unsafe APT trusted key directory")
    keys = sorted(directory.glob("*.asc"))
    if not keys:
        raise PublishError("No APT trusted public keys configured")
    with tempfile.TemporaryDirectory(prefix="packsphere-apt-trust-") as home:
        os.chmod(home, 0o700)
        loaded = set()
        for key in keys:
            try:
                fd = os.open(key, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(fd, "rb") as source:
                    info = os.fstat(source.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                        raise PublishError("Unsafe APT trusted public key")
                    payload = source.read(1024 * 1024 + 1)
                    if not payload or len(payload) > 1024 * 1024 or os.fstat(source.fileno()).st_size != len(payload):
                        raise PublishError("Invalid or changing APT trusted public key")
            except OSError as exc:
                raise PublishError("Cannot securely read APT trusted public key") from exc
            frozen = Path(home) / f"trusted-{len(loaded)}.asc"
            frozen.write_bytes(payload)
            frozen.chmod(0o600)
            output = _run(
                [
                    "gpg",
                    "--homedir",
                    home,
                    "--batch",
                    "--show-keys",
                    "--with-colons",
                    "--import-options",
                    "show-only",
                    str(frozen),
                ]
            )
            identities = re.findall(r"^fpr:(?:[^:]*:){8}([0-9A-Fa-f]{40,64}):", output, re.M)
            if len(identities) != 1:
                raise PublishError("APT trust file requires exactly one complete fingerprint")
            identity = identities[0].upper()
            try:
                policy.verify(identity)
            except SigningPolicyError as exc:
                raise PublishError("APT public key is not authorized") from exc
            if identity in loaded:
                raise PublishError("Duplicate APT trusted public key")
            loaded.add(identity)
            _run(["gpg", "--homedir", home, "--batch", "--import", str(frozen)])
        if loaded != set(policy.active):
            raise PublishError("APT trusted keys do not match active signing policy")
        yield home


def _isolated_rpm_trust(policy: SigningPolicy):
    """Verify public keys by full fingerprint and import only approved keys to an ephemeral RPM DB.

    PACKSPHERE_RPM_TRUSTED_KEY_DIR is an operator-controlled directory of armored
    public keys. Never accept key material from an uploaded repository.
    """
    from contextlib import contextmanager

    @contextmanager
    def trust():
        raw = os.environ.get("PACKSPHERE_RPM_TRUSTED_KEY_DIR", "")
        if not raw or not Path(raw).is_absolute():
            raise PublishError("RPM signing policy requires an absolute trusted key directory")
        directory = Path(raw)
        if directory.is_symlink() or not directory.is_dir():
            raise PublishError("Invalid RPM trusted key directory")
        mode = directory.stat().st_mode
        if mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise PublishError("RPM trusted key directory is writable by untrusted users")
        keys = sorted(directory.glob("*.asc"))
        if not keys:
            raise PublishError("No RPM trusted public keys configured")
        with tempfile.TemporaryDirectory(prefix="packsphere-rpm-trust-") as db:
            loaded = set()
            for key in keys:
                if key.is_symlink() or not key.is_file() or key.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                    raise PublishError("Unsafe RPM trusted public key")
                # Freeze the trusted input once: gpg and rpm must inspect identical bytes.
                # O_NOFOLLOW defeats a symlink swapped into place after the initial check.
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                try:
                    fd = os.open(key, flags)
                    with os.fdopen(fd, "rb") as source:
                        st = os.fstat(source.fileno())
                        if not stat.S_ISREG(st.st_mode) or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                            raise PublishError("Unsafe RPM trusted public key")
                        payload = source.read(1024 * 1024 + 1)
                        if not payload or len(payload) > 1024 * 1024:
                            raise PublishError("Invalid RPM trusted public key size")
                        if os.fstat(source.fileno()).st_size != len(payload):
                            raise PublishError("RPM trusted public key changed during reading")
                except OSError as exc:
                    raise PublishError("Cannot securely read RPM trusted public key") from exc
                frozen = Path(db) / f"trusted-{len(loaded)}.asc"
                with frozen.open("xb") as destination:
                    destination.write(payload)
                frozen.chmod(0o600)
                output = _run(
                    ["gpg", "--batch", "--show-keys", "--with-colons", "--import-options", "show-only", str(frozen)]
                )
                identities = re.findall(r"^fpr:(?:[^:]*:){8}([0-9A-Fa-f]{40,64}):", output, re.M)
                # Fail closed when an export contains multiple fingerprints or subkeys:
                # the operator must supply one unambiguous signing key per file.
                if len(identities) != 1:
                    raise PublishError("RPM trust file requires exactly one complete fingerprint")
                identity = identities[0].upper()
                try:
                    policy.verify(identity)
                except SigningPolicyError as exc:
                    raise PublishError("RPM public key is not authorized") from exc
                if identity in loaded:
                    raise PublishError("Duplicate RPM trusted key")
                loaded.add(identity)
                _run(["rpm", "--dbpath", db, "--import", str(frozen)])
            if loaded != set(policy.active):
                raise PublishError("RPM trusted key files do not match active policy")
            yield db

    return trust()


def verify_rpm_package_signatures(folder: Path, policy: SigningPolicy | None = None) -> dict:
    """Require trusted cryptographic signatures on every RPM, not only digests."""
    package_dir = folder / "Packages"
    if package_dir.is_symlink() or not package_dir.is_dir():
        raise PublishError("Unsafe RPM Packages directory")
    packages = sorted(package_dir.glob("*.rpm"))
    if not packages:
        raise PublishError("Signed RPM repository has no packages")
    # A private RPM database prevents host-installed keys from silently expanding trust.
    from contextlib import nullcontext

    trust = _isolated_rpm_trust(policy) if policy is not None else nullcontext(None)
    with trust as dbpath:
        for package in packages:
            if package.is_symlink() or not package.is_file():
                raise PublishError("Unsafe RPM package")
            before = package.stat()
            result = _run(
                ["rpmkeys", *(["--dbpath", dbpath] if dbpath else []), "--checksig", "--verbose", str(package)]
            )
            signatures = [
                line
                for line in result.splitlines()
                if "Signature" in line and any(x in line for x in ("RSA", "DSA", "PGP", "GPG"))
            ]
            if not signatures or any(not line.rstrip().endswith(": OK") for line in signatures):
                raise PublishError("RPM package signature missing or not trusted")
            if re.search(r"NOT OK|NOKEY|BAD|MISSING|NOTTRUSTED", result, re.I):
                raise PublishError("RPM package signature not trusted")
            after = package.stat()
            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev,
                after.st_ino,
                after.st_size,
                after.st_mtime_ns,
            ):
                raise PublishError("RPM package changed during verification")
            if policy is not None:
                # rpmkeys reports the OpenPGP key ID, not the full fingerprint.
                # Require an unambiguous match to one explicitly approved fingerprint.
                # The cryptographic signature itself is verified by rpmkeys.
                ids = re.findall(r"key ID ([0-9a-fA-F]{8,16})\b", result, re.I)
                if not ids or len(ids) != len(signatures):
                    raise PublishError("RPM signer key ID not available for policy validation")
                for key_id in ids:
                    matched = [f for f in policy.active if f.endswith(key_id.upper())]
                    if len(matched) != 1 or any(f.endswith(key_id.upper()) for f in policy.retired):
                        raise PublishError("RPM package signer not uniquely authorized by policy")
    return {"verified_packages": len(packages)}


def verify_repository_signatures(
    base: Path,
    generation: str,
    kind: str,
    distribution: str,
    fingerprint: str | None = None,
    policy: SigningPolicy | None = None,
) -> dict:
    """Validate repository metadata signature in an immutable generation."""
    if not SAFE.fullmatch(distribution) or kind not in {"apt", "rpm"}:
        raise PublishError("Invalid repository coordinates")
    verify_generation(base, generation)
    folder = base / "generations" / generation
    if kind == "apt":
        release = folder / "dists" / distribution / "Release"
        signature = folder / "dists" / distribution / "Release.gpg"
        if not signature.is_file() or not (folder / "dists" / distribution / "InRelease").is_file():
            raise PublishError("Missing APT release signatures")
        from contextlib import nullcontext

        with _isolated_apt_trust(policy) if policy is not None else nullcontext(None) as home:
            result = verify_signature(release, signature, fingerprint, **({"gnupg_home": home} if home else {}))
            inline = verify_signature(
                folder / "dists" / distribution / "InRelease",
                fingerprint=fingerprint,
                **({"gnupg_home": home} if home else {}),
            )
            if inline["signer"] != result["signer"]:
                raise PublishError("APT Release.gpg and InRelease use different signing keys")
    else:
        metadata = folder / "repodata" / "repomd.xml"
        signature = folder / "repodata" / "repomd.xml.asc"
        if not signature.is_file():
            raise PublishError("Missing RPM metadata signature")
        result = verify_signature(metadata, signature, fingerprint)
    if kind == "rpm" and policy is not None:
        verify_rpm_package_signatures(folder, policy)
    if policy is not None:
        try:
            policy.verify(result["signer"])
        except SigningPolicyError as exc:
            raise PublishError(str(exc)) from exc
    return {"generation": generation, **result}


def verify_generation(base: Path, generation: str) -> dict:
    """Validate every regular file of an immutable generation, rejecting untracked files.

    Symlinks, duplicate manifest entries, absolute/traversal paths and untracked files
    are rejected. This prevents a damaged generation from being used for rollback.
    """
    if not re.fullmatch(r"[a-f0-9]{32}", generation):
        raise PublishError("Invalid generation")
    folder = base / "generations" / generation
    manifest = folder / "SHA256SUMS"
    if not manifest.is_file() or manifest.is_symlink():
        raise PublishError("Generation has no safe SHA256SUMS")
    expected = {}
    for line in manifest.read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise PublishError("Malformed snapshot checksum")
        digest, relative = match.groups()
        path = Path(relative)
        if path.is_absolute() or any(part in (".", "..") for part in path.parts) or relative == "SHA256SUMS":
            raise PublishError("Unsafe snapshot path")
        if relative in expected:
            raise PublishError("Duplicate snapshot entry")
        expected[relative] = digest
    discovered = set()
    for target in folder.rglob("*"):
        if target.is_symlink():
            raise PublishError("Snapshot symlinks are forbidden")
        if target.is_dir():
            continue
        if not target.is_file():
            raise PublishError("Unexpected snapshot filesystem entry")
        relative = target.relative_to(folder).as_posix()
        if relative == "SHA256SUMS":
            continue
        discovered.add(relative)
        digest = expected.get(relative)
        if digest is None:
            raise PublishError("Untracked snapshot file")
        with target.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != digest:
            raise PublishError("Snapshot checksum mismatch")
    if discovered != set(expected):
        raise PublishError("Missing snapshot file")
    return {"generation": generation, "verified_files": len(discovered)}


def prune_generations(base: Path, keep: int = 3, dry_run: bool = True) -> dict:
    """Keep CURRENT and newest other snapshots; dry run is the default."""
    if not 1 <= keep <= 1000:
        raise PublishError("Invalid retention count")
    with repository_lock(base):
        current = current_generation(base)
        parent = base / "generations"
        candidates = (
            [p for p in parent.iterdir() if p.is_dir() and re.fullmatch(r"[a-f0-9]{32}", p.name)]
            if parent.is_dir()
            else []
        )
        candidates.sort(key=lambda p: (p.stat().st_mtime_ns, p.name), reverse=True)
        retained = set(p.name for p in candidates[:keep])
        if current:
            retained.add(current)
        removed = [p for p in candidates if p.name not in retained]
        if not dry_run:
            for p in removed:
                shutil.rmtree(p)
        return {
            "dry_run": dry_run,
            "current": current,
            "retained": sorted(retained),
            "removed": [p.name for p in removed],
        }


def _publish_unlocked(
    root: Path,
    tenant_id: int,
    project: str,
    kind: str,
    channel: str,
    distribution: str,
    artifacts: list[tuple[str, Path]],
    gpg_fingerprint: str | None = None,
    meter=None,
):
    """Build immutable generation. Only an explicit pointer file changes on commit."""
    for value in (project, channel, distribution):
        if not SAFE.fullmatch(value):
            raise PublishError("Invalid repository identifier")
    if kind not in ("apt", "rpm"):
        raise PublishError("Unsupported repository format")
    if not artifacts:
        raise PublishError("At least one artifact required")
    if gpg_fingerprint and not re.fullmatch(r"[0-9A-Fa-f]{40,64}", gpg_fingerprint):
        raise PublishError("Invalid signing key fingerprint")
    policy = configured_signing_policy()
    if policy is not None:
        if not gpg_fingerprint:
            raise PublishError("Signing policy requires a signing fingerprint")
        try:
            policy.verify(gpg_fingerprint)
        except SigningPolicyError as exc:
            raise PublishError(str(exc)) from exc
    _validate_artifacts(artifacts, kind)
    base = Path(root) / "repositories" / str(tenant_id) / project / kind / channel / distribution
    generations = base / "generations"
    generations.mkdir(parents=True, exist_ok=True)
    generation = uuid.uuid4().hex
    stage = Path(tempfile.mkdtemp(prefix=".build-", dir=generations))
    try:
        if kind == "rpm":
            target = stage / "Packages"
            target.mkdir()
            for name, source in artifacts:
                if not name.endswith(".rpm"):
                    raise PublishError("Only RPM packages allowed")
                shutil.copyfile(source, target / name)
            _run(["createrepo_c", "--checksum", "sha256", str(stage)])
            if gpg_fingerprint:
                _run(
                    [
                        "gpg",
                        "--batch",
                        "--yes",
                        "--local-user",
                        gpg_fingerprint,
                        "--armor",
                        "--detach-sign",
                        "--output",
                        str(stage / "repodata/repomd.xml.asc"),
                        str(stage / "repodata/repomd.xml"),
                    ]
                )
        else:
            pool = stage / "pool" / "main"
            pool.mkdir(parents=True)
            for name, source in artifacts:
                if not name.endswith(".deb"):
                    raise PublishError("Only DEB packages allowed")
                shutil.copyfile(source, pool / name)
            architectures = sorted({_deb_architecture(source) for _, source in artifacts} - {"all"})
            if not architectures:
                architectures = ["amd64", "arm64"]
            output = _run(["apt-ftparchive", "packages", "pool"], cwd=stage)
            for architecture in architectures:
                # Select architecture-specific and architecture-independent entries.

                chunks = [chunk for chunk in output.split("\n\n") if chunk.strip()]
                packages = "\n\n".join(
                    chunk
                    for chunk in chunks
                    if re.search(r"^Architecture:\s*(?:" + architecture + r"|all)\s*$", chunk, re.M)
                )
                if packages:
                    packages += "\n\n"
                binary = stage / "dists" / distribution / "main" / f"binary-{architecture}"
                binary.mkdir(parents=True)
                (binary / "Packages").write_text(packages)
                import gzip

                with open(binary / "Packages.gz", "wb") as sink:
                    with gzip.GzipFile(fileobj=sink, mode="wb", mtime=0) as gz:
                        gz.write(packages.encode())
            release = _run(["apt-ftparchive", "release", f"dists/{distribution}"], cwd=stage)
            (stage / "dists" / distribution / "Release").write_text(
                f"Suite: {distribution}\nCodename: {distribution}\nComponents: main\n"
                f"Architectures: {' '.join(architectures)}\n" + release
            )
            if gpg_fingerprint:
                rel = stage / "dists" / distribution / "Release"
                _run(
                    [
                        "gpg",
                        "--batch",
                        "--yes",
                        "--local-user",
                        gpg_fingerprint,
                        "--armor",
                        "--detach-sign",
                        "--output",
                        str(rel.parent / "Release.gpg"),
                        str(rel),
                    ]
                )
                _run(
                    [
                        "gpg",
                        "--batch",
                        "--yes",
                        "--local-user",
                        gpg_fingerprint,
                        "--clearsign",
                        "--output",
                        str(rel.parent / "InRelease"),
                        str(rel),
                    ]
                )
        manifest = []
        for file in sorted(stage.rglob("*")):
            if file.is_file():
                with file.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                manifest.append(f"{digest}  {file.relative_to(stage)}")
        (stage / "SHA256SUMS").write_text("\n".join(manifest) + "\n")
        # Validate the staged checksums before the directory becomes visible.
        final = generations / generation
        os.replace(stage, final)
        verify_generation(base, generation)
        policy = configured_signing_policy()
        if policy is not None and not gpg_fingerprint:
            raise PublishError("Signing policy requires a signed repository")
        if gpg_fingerprint or policy is not None:
            verify_repository_signatures(base, generation, kind, distribution, gpg_fingerprint, policy=policy)
        # Immutable generation files remain addressable for rollback. Pointer update is atomic.
        if meter is not None:
            meter.prepare(base, generation)
        activate_generation(base, generation)
        return {
            "generation": generation,
            "kind": kind,
            "project": project,
            "channel": channel,
            "distribution": distribution,
            "files": len(manifest),
        }
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def publish(
    root: Path,
    tenant_id: int,
    project: str,
    kind: str,
    channel: str,
    distribution: str,
    artifacts: list[tuple[str, Path]],
    gpg_fingerprint: str | None = None,
    *,
    meter=None,
    fencing_engine=None,
    fencing_resource=None,
):
    if (fencing_engine is None) != (fencing_resource is None):
        raise PublishError("Writer fencing engine and resource must be configured together")
    if any(not SAFE.fullmatch(v) for v in (project, channel, distribution)) or kind not in ("apt", "rpm"):
        raise PublishError("Invalid repository coordinates")
    base = Path(root) / "repositories" / str(tenant_id) / project / kind / channel / distribution
    # Reject unauthorized signing before creating any publication directory.
    policy = configured_signing_policy()
    if policy is not None:
        if not gpg_fingerprint:
            raise PublishError("Signing policy requires a signing fingerprint")
        try:
            policy.verify(gpg_fingerprint)
        except SigningPolicyError as exc:
            raise PublishError(str(exc)) from exc
    fence = (
        coordinated_writer_lock(fencing_engine, fencing_resource)
        if fencing_engine is not None
        else nullcontext(lambda: None)
    )
    # Hold the shared advisory lock until the generation and CURRENT pointer
    # have both been published and fsynced. The local lock alone is not enough
    # to coordinate with an independent recovery capture on another pod.
    try:
        with fence as assert_fence:
            assert_fence()
            with repository_lock(base):
                result = _publish_unlocked(
                    root, tenant_id, project, kind, channel, distribution, artifacts, gpg_fingerprint, meter
                )
                if meter is not None:
                    meter.finish(result)
            assert_fence()
            return result
    except WriterFenceBusy as exc:
        raise PublishError("Recovery capture blocks repository publication") from exc


def resolve_generation(
    root: Path, tenant_id: int, project: str, kind: str, channel: str, distribution: str, generation: str, path: str
):
    if any(not SAFE.fullmatch(v) for v in (project, kind, channel, distribution)) or kind not in ("apt", "rpm"):
        raise FileNotFoundError()
    if not re.fullmatch(r"[a-f0-9]{32}", generation):
        raise FileNotFoundError()
    base = (
        Path(root)
        / "repositories"
        / str(tenant_id)
        / project
        / kind
        / channel
        / distribution
        / "generations"
        / generation
    )
    target = (base / path).resolve()
    if not target.is_relative_to(base.resolve()) or not target.is_file():
        raise FileNotFoundError()
    return target


def resolve(root: Path, tenant_id: int, project: str, kind: str, channel: str, distribution: str, path: str):
    for value in (project, kind, channel, distribution):
        if not SAFE.fullmatch(value):
            raise FileNotFoundError()
    base = Path(root) / "repositories" / str(tenant_id) / project / kind / channel / distribution
    current = (base / "CURRENT").read_text().strip()
    if not re.fullmatch("[a-f0-9]{32}", current):
        raise FileNotFoundError()
    target = (base / "generations" / current / path).resolve()
    if not target.is_relative_to((base / "generations" / current).resolve()) or not target.is_file():
        raise FileNotFoundError()
    return target
