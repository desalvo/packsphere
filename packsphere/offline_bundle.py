"""Offline quiesced PackSphere POSIX + database recovery bundle.

This utility requires an operator-enforced write freeze, not online snapshot isolation.
Restore is non-destructive and staged; PostgreSQL dumps require separate pg_restore.
"""

from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile
import tempfile
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import subprocess
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from .artifact_snapshot import create_snapshot, verify_snapshot, restore_snapshot

CHUNK = 1024 * 1024
FORMAT = "packsphere-offline-recovery-v1"
MAX_CONFIG_BYTES = 256 * 1024
SAFE_CONFIG_KEYS = frozenset(
    {
        "site_name",
        "public_url",
        "timezone",
        "default_language",
        "registration_enabled",
        "max_upload_mib",
        "default_user_quota_gib",
        "ingress_class",
        "ingress_host",
        "enable_https",
        "documentation_url",
    }
)


def _validated_configuration(path):
    source = Path(path)
    if _regular(source) > MAX_CONFIG_BYTES:
        raise ValueError("Configuration snapshot exceeds limit")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid configuration JSON") from exc
    if not isinstance(data, dict) or not data or set(data) - SAFE_CONFIG_KEYS:
        raise ValueError("Configuration includes unsupported or sensitive keys")
    if any(
        type(value) not in (str, int, bool, float) or (isinstance(value, str) and len(value) > 2048)
        for value in data.values()
    ):
        raise ValueError("Configuration values must be bounded scalars")
    encoded = (json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    if len(encoded) > MAX_CONFIG_BYTES:
        raise ValueError("Configuration exceeds limit")
    return encoded


MAX_SECRETS_BYTES = 256 * 1024
ENVELOPE_FORMAT = "packsphere-secrets-aes256gcm-v1"
SECRET_ENVELOPE = ENVELOPE_FORMAT  # Compatibility alias for the public format identifier.
SECRET_AAD = b"PackSphere recovery encrypted secrets v1"


def _passphrase(path):
    source = Path(path)
    if _regular(source) > 8192:
        raise ValueError("Passphrase file too large")
    if source.stat().st_mode & 0o077:
        raise ValueError("Passphrase file must not be group or world accessible")
    data = source.read_bytes().rstrip(b"\r\n")
    if len(data) < 16:
        raise ValueError("Passphrase must contain at least 16 bytes")
    return data


def _secrets_json(path):
    source = Path(path)
    if _regular(source) > MAX_SECRETS_BYTES:
        raise ValueError("Secrets JSON too large")
    if source.stat().st_mode & 0o077:
        raise ValueError("Secrets source must not be group or world accessible")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid secrets JSON") from exc
    if (
        not isinstance(data, dict)
        or not data
        or any(
            not isinstance(k, str) or not k or len(k) > 128 or not isinstance(v, str) or len(v) > 16384
            for k, v in data.items()
        )
    ):
        raise ValueError("Secrets must be a nonempty mapping of names to string values")
    encoded = (json.dumps(data, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    if len(encoded) > MAX_SECRETS_BYTES:
        raise ValueError("Secrets JSON too large")
    return encoded


def _encrypt_secrets(secrets_path, passphrase_file):
    plaintext = _secrets_json(secrets_path)
    salt, nonce = os.urandom(16), os.urandom(12)
    key = hashlib.scrypt(_passphrase(passphrase_file), salt=salt, n=2**15, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, SECRET_AAD)
    return (
        json.dumps(
            {
                "format": SECRET_ENVELOPE,
                "salt": base64.b64encode(salt).decode(),
                "nonce": base64.b64encode(nonce).decode(),
                "ciphertext": base64.b64encode(ciphertext).decode(),
            },
            sort_keys=True,
        )
        + "\n"
    ).encode()


def _decrypt_secrets(envelope_path, passphrase_file):
    if _regular(envelope_path) > MAX_SECRETS_BYTES * 2:
        raise ValueError("Encrypted secrets envelope too large")
    try:
        envelope = json.loads(Path(envelope_path).read_text(encoding="utf-8"))
        if envelope["format"] != SECRET_ENVELOPE or set(envelope) != {"format", "salt", "nonce", "ciphertext"}:
            raise ValueError("Unsupported encrypted secrets envelope")
        salt = base64.b64decode(envelope["salt"], validate=True)
        nonce = base64.b64decode(envelope["nonce"], validate=True)
        ciphertext = base64.b64decode(envelope["ciphertext"], validate=True)
        if len(salt) != 16 or len(nonce) != 12 or len(ciphertext) > MAX_SECRETS_BYTES + 16:
            raise ValueError("Invalid encrypted secrets envelope")
        key = hashlib.scrypt(
            _passphrase(passphrase_file), salt=salt, n=2**15, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024
        )
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, SECRET_AAD)
        payload = json.loads(plaintext.decode("utf-8"))
        if (
            not isinstance(payload, dict)
            or not payload
            or any(not isinstance(k, str) or not isinstance(v, str) for k, v in payload.items())
        ):
            raise ValueError("Invalid decrypted secret values")
        return plaintext
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("Invalid encrypted secrets envelope or passphrase") from exc
    except Exception as exc:
        raise ValueError("Secrets authentication failed or incorrect passphrase") from exc


def decrypt_staged_secrets(restored_directory, passphrase_file, destination):
    root = Path(restored_directory)
    source = root / "secrets.enc"
    data = _decrypt_secrets(source, passphrase_file)
    target = Path(destination).absolute()
    if target.exists() or target.is_symlink():
        raise FileExistsError("Secrets destination already exists")
    if not target.parent.is_dir() or target.parent.is_symlink():
        raise ValueError("Invalid secrets destination parent")
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {"secrets_decrypted_to": str(target), "activation_required": True}


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for data in iter(lambda: stream.read(CHUNK), b""):
            h.update(data)
    return h.hexdigest()


def _regular(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("Only regular non-hardlinked files are allowed")
    return s.st_size


def create(
    database_file,
    artifact_root,
    destination,
    *,
    quiesced=False,
    configuration=None,
    secrets=None,
    secrets_passphrase_file=None,
    assert_freeze=None,
):
    if not quiesced:
        raise ValueError("Explicit --quiesced acknowledgement required: freeze all application writers first")
    db = Path(database_file).absolute()
    root = Path(artifact_root).absolute()
    out = Path(destination).absolute()
    size = _regular(db)
    config_data = _validated_configuration(configuration) if configuration is not None else None
    if bool(secrets) != bool(secrets_passphrase_file):
        raise ValueError("Both secrets and secrets passphrase file are required")
    secrets_data = _encrypt_secrets(secrets, secrets_passphrase_file) if secrets else None
    if db.suffix not in (".dump", ".sqlite3"):
        raise ValueError("Expected .dump PostgreSQL or .sqlite3 SQLite database backup")
    if out.exists() or out.is_symlink():
        raise FileExistsError("Bundle destination exists")
    if not out.parent.is_dir() or out.parent.is_symlink():
        raise ValueError("Invalid parent")
    if root in out.parents or db == out:
        raise ValueError("Bundle must reside outside artifact source")
    if assert_freeze is not None:
        assert_freeze()
    with tempfile.TemporaryDirectory(prefix=".packsphere-bundle-", dir=out.parent) as scratch:
        artifacts = Path(scratch) / "artifacts.tar"
        create_snapshot(root, artifacts)
        if assert_freeze is not None:
            assert_freeze()
        items = {
            "database": {"name": "database" + db.suffix, "size": size, "sha256": digest(db)},
            "artifacts": {"name": "artifacts.tar", "size": _regular(artifacts), "sha256": digest(artifacts)},
        }
        if config_data is not None:
            items["configuration"] = {
                "name": "configuration.json",
                "size": len(config_data),
                "sha256": hashlib.sha256(config_data).hexdigest(),
            }
        if secrets_data is not None:
            items["secrets"] = {
                "name": "secrets.enc",
                "size": len(secrets_data),
                "sha256": hashlib.sha256(secrets_data).hexdigest(),
            }
        manifest = {"format": FORMAT, "quiesced_acknowledged": True, "files": items}
        fd, temp = tempfile.mkstemp(prefix=".packsphere-offline-", dir=out.parent)
        try:
            with os.fdopen(fd, "wb") as sink:
                os.fchmod(sink.fileno(), 0o600)
                with tarfile.open(fileobj=sink, mode="w") as tar:
                    data = json.dumps(manifest, sort_keys=True).encode()
                    ti = tarfile.TarInfo("MANIFEST.json")
                    ti.size = len(data)
                    tar.addfile(ti, io.BytesIO(data))
                    for key, source in (("database", db), ("artifacts", artifacts)):
                        if assert_freeze is not None:
                            assert_freeze()
                        entry = items[key]
                        ti = tarfile.TarInfo(entry["name"])
                        ti.size = entry["size"]
                        if _regular(source) != entry["size"] or digest(source) != entry["sha256"]:
                            raise ValueError("Source changed during snapshot")
                        with source.open("rb") as handle:
                            tar.addfile(ti, handle)
                    if config_data is not None:
                        ti = tarfile.TarInfo("configuration.json")
                        ti.size = len(config_data)
                        tar.addfile(ti, io.BytesIO(config_data))
                    if secrets_data is not None:
                        ti = tarfile.TarInfo("secrets.enc")
                        ti.size = len(secrets_data)
                        tar.addfile(ti, io.BytesIO(secrets_data))
                sink.flush()
                os.fsync(sink.fileno())
            if assert_freeze is not None:
                assert_freeze()
            os.link(temp, out, follow_symlinks=False)
        finally:
            Path(temp).unlink(missing_ok=True)
    return {
        "bundle": str(out),
        "database_bytes": size,
        "artifact_bytes": items["artifacts"]["size"],
        "configuration_included": config_data is not None,
        "encrypted_secrets_included": secrets_data is not None,
        "quiesced_acknowledged": True,
    }


def _extract_checked(bundle, scratch):
    with tarfile.open(bundle, "r:") as tar:
        members = tar.getmembers()
        if (
            len(members) not in (3, 4, 5)
            or [m.name for m in members[:1]] != ["MANIFEST.json"]
            or any(not m.isfile() for m in members)
        ):
            raise ValueError("Unexpected archive structure")
        if members[0].size > 65536:
            raise ValueError("Oversized manifest")
        manifest = json.load(tar.extractfile(members[0]))
        if manifest.get("format") != FORMAT or manifest.get("quiesced_acknowledged") is not True:
            raise ValueError("Unsupported bundle")
        files = manifest.get("files")
        if (
            not isinstance(files, dict)
            or not {"database", "artifacts"} <= set(files)
            or set(files) - {"database", "artifacts", "configuration", "secrets"}
        ):
            raise ValueError("Invalid bundle manifest")
        if len(members) != len(files) + 1:
            raise ValueError("Bundle members mismatch")
        outputs = {}
        for key, member in zip(
            ("database", "artifacts")
            + (("configuration",) if "configuration" in files else ())
            + (("secrets",) if "secrets" in files else ()),
            members[1:],
        ):
            entry = files[key]
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("name"), str)
                or entry["name"] != member.name
                or entry["name"]
                not in ("database.dump", "database.sqlite3", "artifacts.tar", "configuration.json", "secrets.enc")
                or (key == "secrets" and member.name != "secrets.enc")
                or (key == "artifacts" and member.name != "artifacts.tar")
                or (key == "database" and not member.name.startswith("database."))
                or (key == "configuration" and member.name != "configuration.json")
            ):
                raise ValueError("Unexpected bundle member")
            if type(entry.get("size")) is not int or entry["size"] < 0 or entry["size"] != member.size:
                raise ValueError("Invalid member length")
            target = scratch / member.name
            h = hashlib.sha256()
            length = 0
            with target.open("xb") as sink:
                stream = tar.extractfile(member)
                for block in iter(lambda: stream.read(CHUNK), b""):
                    h.update(block)
                    length += len(block)
                    sink.write(block)
                sink.flush()
                os.fsync(sink.fileno())
            if length != entry["size"] or h.hexdigest() != entry["sha256"]:
                raise ValueError("Bundle checksum mismatch")
            if key == "configuration":
                _validated_configuration(target)
            if key == "secrets":
                try:
                    obj = json.loads(target.read_text())
                    if obj.get("format") != SECRET_ENVELOPE:
                        raise ValueError("Unrecognized encryption")
                except (ValueError, UnicodeError) as exc:
                    raise ValueError("Invalid encrypted secrets") from exc
            outputs[key] = target
        verify_snapshot(outputs["artifacts"])
        if outputs["database"].suffix == ".sqlite3":
            import sqlite3

            connection = sqlite3.connect(f"file:{outputs['database']}?mode=ro", uri=True)
            try:
                if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Invalid SQLite backup")
            finally:
                connection.close()
        elif outputs["database"].open("rb").read(5) != b"PGDMP":
            raise ValueError("Invalid PostgreSQL dump header")
        return manifest, outputs


def verify(bundle):
    with tempfile.TemporaryDirectory(prefix=".packsphere-verify-") as directory:
        manifest, _ = _extract_checked(Path(bundle), Path(directory))
        return {
            "verified": True,
            "files": {key: info["size"] for key, info in manifest["files"].items()},
            "database_format": manifest["files"]["database"]["name"].split(".")[-1],
        }


def _publish_staged_directory(source: Path, destination: Path):
    """Atomically publish a finished restore without clobbering another writer."""
    import ctypes
    import errno
    import platform

    if os.name != "posix" or platform.system() != "Linux":
        raise RuntimeError("Atomic no-replace restore requires Linux renameat2")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Restore destination exists")
    libc = ctypes.CDLL(None, use_errno=True)
    renameat2 = getattr(libc, "renameat2", None)
    if renameat2 is None:
        raise RuntimeError("Atomic no-replace restore requires renameat2")
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    # Synchronize staged regular files/directories before exposing the tree.
    for current, directories, filenames in os.walk(source, followlinks=False):
        for filename in filenames:
            name = Path(current) / filename
            if name.is_symlink() or not name.is_file():
                raise ValueError("Unsafe staged file")
            fd = os.open(name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        fd = os.open(current, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1) != 0:
        err = ctypes.get_errno()
        if err in (errno.EEXIST, errno.ENOTEMPTY):
            raise FileExistsError("Restore destination exists")
        raise OSError(err, os.strerror(err), str(destination))
    parent_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def restore(bundle, target_root):
    root = Path(target_root).absolute()
    if root.exists() or root.is_symlink():
        raise FileExistsError("Restore destination exists")
    if not root.parent.is_dir() or root.parent.is_symlink():
        raise ValueError("Invalid restore parent")
    with tempfile.TemporaryDirectory(prefix=".packsphere-offline-restore-", dir=root.parent) as directory:
        staging = Path(directory)
        manifest, files = _extract_checked(Path(bundle), staging)
        result = staging / "result"
        result.mkdir(mode=0o700)
        shutil.copyfile(files["database"], result / manifest["files"]["database"]["name"])
        os.chmod(result / manifest["files"]["database"]["name"], 0o600)
        restore_snapshot(files["artifacts"], result / "artifacts")
        if "configuration" in files:
            shutil.copyfile(files["configuration"], result / "configuration.json")
            os.chmod(result / "configuration.json", 0o600)
        if "secrets" in files:
            shutil.copyfile(files["secrets"], result / "secrets.enc")
            os.chmod(result / "secrets.enc", 0o600)
        # Publish the fully prepared tree in one same-filesystem rename. A failed
        # extraction never exposes a half-populated destination to an operator.
        # Linux renameat2(RENAME_NOREPLACE) prevents overwriting a concurrently
        # created destination; fail closed if the primitive is unavailable.
        _publish_staged_directory(result, root)
    return {
        "destination": str(root),
        "database_dump": manifest["files"]["database"]["name"],
        "staged": True,
        "database_imported": False,
        "configuration_staged": "configuration" in manifest["files"],
        "encrypted_secrets_staged": "secrets" in manifest["files"],
    }


def inspect_staged_restore(restored_directory, *, check_artifacts=True):
    """Validate a staged offline recovery without activating it or reading secrets.

    This is an operational preflight, not a substitute for a running app smoke test.
    """
    root = Path(restored_directory).absolute()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Staged restore directory must exist and must not be a symlink")
    database_candidates = [root / "database.dump", root / "database.sqlite3"]
    present = [file for file in database_candidates if file.exists() or file.is_symlink()]
    if len(present) != 1:
        raise ValueError("Exactly one staged database backup is required")
    database = present[0]
    db_size = _regular(database)
    if database.suffix == ".dump":
        with database.open("rb") as handle:
            if handle.read(5) != b"PGDMP":
                raise ValueError("Invalid staged PostgreSQL dump header")
        db_kind = "postgresql"
    else:
        import sqlite3

        connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Staged SQLite database failed integrity check")
        finally:
            connection.close()
        db_kind = "sqlite"
    artifacts = root / "artifacts"
    if not artifacts.is_dir() or artifacts.is_symlink():
        raise ValueError("Staged artifacts directory is missing or unsafe")
    counts = {"files": 0, "bytes": 0}
    if check_artifacts:
        for current, directories, filenames in os.walk(artifacts, followlinks=False):
            for name in directories:
                directory = Path(current) / name
                if directory.is_symlink():
                    raise ValueError("Staged artifacts contain a symlink directory")
            for name in filenames:
                file = Path(current) / name
                counts["bytes"] += _regular(file)
                counts["files"] += 1
    configuration = root / "configuration.json"
    config_present = configuration.exists() or configuration.is_symlink()
    config_keys = []
    if config_present:
        _validated_configuration(configuration)
        config_keys = sorted(json.loads(configuration.read_text(encoding="utf-8")))
    secrets_file = root / "secrets.enc"
    secrets_present = secrets_file.exists() or secrets_file.is_symlink()
    if secrets_present:
        if _regular(secrets_file) > MAX_SECRETS_BYTES * 2:
            raise ValueError("Encrypted secrets envelope exceeds size limit")
        try:
            envelope = json.loads(secrets_file.read_text(encoding="utf-8"))
            if (
                not isinstance(envelope, dict)
                or envelope.get("format") != SECRET_ENVELOPE
                or set(envelope) != {"format", "salt", "nonce", "ciphertext"}
            ):
                raise ValueError("Invalid staged encrypted secrets format")
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid staged encrypted secrets JSON") from exc
    return {
        "preflight_ok": True,
        "database": db_kind,
        "database_bytes": db_size,
        "artifacts": counts,
        "artifacts_scanned": bool(check_artifacts),
        "configuration_present": config_present,
        "configuration_keys": config_keys,
        "encrypted_secrets_present": secrets_present,
        "secrets_decrypted": False,
        "installation_activated": False,
        "remaining_steps": [
            "Import database into a separate empty instance if it has not already been imported",
            "Review configuration values for the new environment",
            "Decrypt and install secrets manually using a protected destination",
            "Connect artifact storage to the restored instance while writers are stopped",
            "Run login, repository access, integrity and publish/pull smoke tests before cutover",
        ],
    }


def stage_configuration(restored_directory, destination):
    """Copy allowlisted configuration to a new file without applying it to a live instance."""
    root = Path(restored_directory).absolute()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Unsafe restored directory")
    source = root / "configuration.json"
    payload = _validated_configuration(source)
    target = Path(destination).absolute()
    if not target.parent.is_dir() or target.parent.is_symlink():
        raise ValueError("Invalid configuration destination parent")
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {"configuration_staged_to": str(target), "configuration_applied": False, "keys": sorted(json.loads(payload))}


def restore_postgres_bundle(
    bundle, target_root, destination_url, *, source_url, runner=subprocess.run, engine_factory=create_engine
):
    """Stage verified files and import the bundle dump into a separate empty PostgreSQL DB.

    Requires an operator-quiesced backup and an existing empty database.  The
    destination is never created, cleaned, or overwritten by this command.
    """
    source = make_url(source_url)
    target = make_url(destination_url)
    if source.get_backend_name() != "postgresql" or target.get_backend_name() != "postgresql":
        raise ValueError("PostgreSQL source and destination URLs are required")
    if not source.database or not target.database:
        raise ValueError("Named source and destination databases are required")

    def identity(url):
        return (url.host or "localhost", url.port or 5432, url.database)

    if identity(source) == identity(target):
        raise ValueError("Refusing to restore onto source database")
    root = Path(target_root).absolute()
    if root.exists() or root.is_symlink():
        raise FileExistsError("Restore destination already exists")
    if not root.parent.is_dir() or root.parent.is_symlink():
        raise ValueError("Invalid restore destination parent")
    if shutil.which("pg_restore") is None:
        raise RuntimeError("pg_restore executable is required")
    # Verify both contents before contacting or modifying the destination database.
    report = verify(bundle)
    if report["database_format"] != "dump":
        raise ValueError("Bundle is not a PostgreSQL backup")
    engine = engine_factory(target)
    try:
        with engine.connect() as conn:
            count = conn.execute(
                text(
                    "SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg_toast%' AND c.relkind IN ('r','p','v','m','S','f')"
                )
            ).scalar_one()
            if count:
                raise ValueError("Destination database is not empty")
    finally:
        engine.dispose()
    # Verified staged dump is retained for an operator if pg_restore fails.
    staged = restore(bundle, root)
    dump = root / staged["database_dump"]
    check = runner(["pg_restore", "--list", str(dump)], check=True, timeout=120, capture_output=True)
    if not check.stdout.strip():
        raise ValueError("PostgreSQL dump contains no objects")
    # Recheck that database was not populated during bundle extraction.
    engine = engine_factory(target)
    try:
        with engine.connect() as conn:
            count = conn.execute(
                text(
                    "SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg_toast%' AND c.relkind IN ('r','p','v','m','S','f')"
                )
            ).scalar_one()
            if count:
                raise ValueError("Destination populated during restore staging")
    finally:
        engine.dispose()
    cmd = [
        "pg_restore",
        "--exit-on-error",
        "--single-transaction",
        "--no-owner",
        "--no-privileges",
        "--dbname",
        target.database,
    ]
    if target.host:
        cmd += ["--host", target.host]
    if target.port:
        cmd += ["--port", str(target.port)]
    if target.username:
        cmd += ["--username", target.username]
    cmd.append(str(dump))
    env = dict(os.environ)
    if target.password:
        env["PGPASSWORD"] = target.password
    runner(cmd, check=True, timeout=3600, capture_output=True, env=env)
    return {
        **staged,
        "database_imported": True,
        "destination_database": target.database,
        "artifacts_staged": True,
        "activation_required": True,
    }


def main():
    parser = argparse.ArgumentParser(description="Offline coordinated bundle (requires quiesced writers)")
    sub = parser.add_subparsers(dest="command", required=True)
    create_p = sub.add_parser("create")
    create_p.add_argument("database")
    create_p.add_argument("storage")
    create_p.add_argument("bundle")
    create_p.add_argument("--quiesced", action="store_true")
    create_p.add_argument("--configuration", help="Allowlisted, secret-free JSON settings snapshot")
    create_p.add_argument("--secrets", help="0600 JSON secret mapping to encrypt")
    create_p.add_argument("--secrets-passphrase-file", help="0600 file with encryption passphrase")
    verify_p = sub.add_parser("verify")
    verify_p.add_argument("bundle")
    restore_p = sub.add_parser("restore")
    restore_p.add_argument("bundle")
    restore_p.add_argument("destination")
    restore_p.add_argument("--postgres-target-url")
    restore_p.add_argument("--postgres-source-url")
    inspect_p = sub.add_parser("inspect-restored")
    inspect_p.add_argument("restored_directory")
    inspect_p.add_argument("--skip-artifact-walk", action="store_true")
    stage_p = sub.add_parser("stage-configuration")
    stage_p.add_argument("restored_directory")
    stage_p.add_argument("destination")
    decrypt_p = sub.add_parser("decrypt-secrets")
    decrypt_p.add_argument("restored_directory")
    decrypt_p.add_argument("destination")
    decrypt_p.add_argument("--passphrase-file", required=True)
    args = parser.parse_args()
    if args.command == "restore" and bool(args.postgres_target_url) != bool(args.postgres_source_url):
        parser.error("Both PostgreSQL source and target URLs are required")
    answer = (
        inspect_staged_restore(args.restored_directory, check_artifacts=not args.skip_artifact_walk)
        if args.command == "inspect-restored"
        else stage_configuration(args.restored_directory, args.destination)
        if args.command == "stage-configuration"
        else decrypt_staged_secrets(args.restored_directory, args.passphrase_file, args.destination)
        if args.command == "decrypt-secrets"
        else create(
            args.database,
            args.storage,
            args.bundle,
            quiesced=args.quiesced,
            configuration=args.configuration,
            secrets=args.secrets,
            secrets_passphrase_file=args.secrets_passphrase_file,
        )
        if args.command == "create"
        else verify(args.bundle)
        if args.command == "verify"
        else restore_postgres_bundle(
            args.bundle, args.destination, args.postgres_target_url, source_url=args.postgres_source_url
        )
        if args.postgres_target_url
        else restore(args.bundle, args.destination)
    )
    print(json.dumps(answer, sort_keys=True))


if __name__ == "__main__":
    main()
