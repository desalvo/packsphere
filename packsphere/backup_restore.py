"""Offline, fail-safe SQLite backup verification and restore to a new database file.

This is intentionally NOT a full PackSphere disaster recovery operation: artifacts,
PostgreSQL, credentials, object storage and deployment state remain separate.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import shutil
import subprocess
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
import tempfile
from pathlib import Path

from .backups import NAME, checksum, read_file
from .config import Settings
from .db import BackupRecord, make_engine, session_factory


def inspect_backup(settings, factory, backup_id: int) -> dict:
    with factory() as session:
        record = session.get(BackupRecord, backup_id)
        if record is None or record.state != "ready":
            raise ValueError("Backup record not found or not ready")
        filename, expected_size, expected_hash = record.filename, record.size, record.sha256
    if not NAME.fullmatch(filename) or not filename.endswith(".sqlite3"):
        raise ValueError("Only SQLite backup restore is supported; PostgreSQL needs a separate pg_restore procedure")
    with read_file(settings, filename) as src:
        size = src.stat().st_size
        digest = checksum(src)
        if size != expected_size or digest != expected_hash:
            raise ValueError("Backup size or SHA-256 mismatch")
        # Open read-only, verify the entire database and reject malformed/non-SQLite input.
        connection = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        try:
            result = connection.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise ValueError("SQLite integrity_check failed")
            table_count = connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        except sqlite3.DatabaseError as exc:
            raise ValueError("Invalid SQLite database backup") from exc
        finally:
            connection.close()
    return {
        "backup_id": backup_id,
        "filename": filename,
        "size": size,
        "sha256": digest,
        "integrity": "ok",
        "tables": table_count,
    }


def restore_sqlite_to_new_file(settings, factory, backup_id: int, destination: str | Path) -> dict:
    """Verify and atomically install a backup into a *new* path; never overwrite data."""
    destination = Path(destination).absolute()
    if destination.is_symlink() or destination.exists():
        raise FileExistsError("Destination already exists; restore never overwrites a database")
    if not destination.parent.is_dir() or destination.parent.is_symlink():
        raise ValueError("Destination parent must exist and must not be a symlink")
    info = inspect_backup(settings, factory, backup_id)
    with read_file(settings, info["filename"]) as source:
        fd, temp = tempfile.mkstemp(prefix=".packsphere-restore-", suffix=".sqlite3", dir=destination.parent)
        try:
            with os.fdopen(fd, "wb") as out, source.open("rb") as inp:
                os.fchmod(out.fileno(), 0o600)
                for chunk in iter(lambda: inp.read(1024 * 1024), b""):
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
            if Path(temp).stat().st_size != info["size"] or checksum(temp) != info["sha256"]:
                raise ValueError("Restore copy changed during transfer")
            # Exclusive creation rather than os.replace; preserve an unexpected competing destination.
            os.link(temp, destination, follow_symlinks=False)
            directory_fd = os.open(str(destination.parent), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            Path(temp).unlink(missing_ok=True)
    return {**info, "destination": str(destination), "restored": True}


def inspect_postgres_backup(settings, factory, backup_id: int, *, runner=subprocess.run) -> dict:
    """Validate a cataloged custom-format PostgreSQL dump without restoring it."""
    with factory() as session:
        record = session.get(BackupRecord, backup_id)
        if record is None or record.state != "ready":
            raise ValueError("Backup record not found or not ready")
        filename, size, digest = record.filename, record.size, record.sha256
    if not NAME.fullmatch(filename) or not filename.endswith(".dump"):
        raise ValueError("Backup is not a PostgreSQL custom-format dump")
    if shutil.which("pg_restore") is None:
        raise RuntimeError("pg_restore executable is required")
    with read_file(settings, filename) as source:
        if source.stat().st_size != size or checksum(source) != digest:
            raise ValueError("Backup size or SHA-256 mismatch")
        with source.open("rb") as stream:
            if stream.read(5) != b"PGDMP":
                raise ValueError("Not a PostgreSQL custom-format dump")
        result = runner(["pg_restore", "--list", str(source)], check=True, timeout=120, capture_output=True)
        if not result.stdout.strip():
            raise ValueError("PostgreSQL dump has no object listing")
    return {
        "backup_id": backup_id,
        "filename": filename,
        "size": size,
        "sha256": digest,
        "format": "postgresql-custom",
        "integrity": "catalog-and-toc-verified",
    }


def restore_postgres_to_empty_database(
    settings, factory, backup_id: int, destination_url: str, *, runner=subprocess.run, engine_factory=create_engine
) -> dict:
    """Restore to a separate EMPTY PostgreSQL DB, fail closed on existing user objects.

    pg_restore --single-transaction ensures SQL errors do not leave partial schemas.
    Operators must create the destination database beforehand; this routine never
    creates/drops databases, cleans schemas or overwrites existing objects.
    """
    source_url = make_url(settings.database_url)
    dest_url = make_url(destination_url)
    if source_url.get_backend_name() != "postgresql" or dest_url.get_backend_name() != "postgresql":
        raise ValueError("PostgreSQL source and destination are required")
    if not dest_url.database or not source_url.database:
        raise ValueError("Source and destination databases must be named")

    def identity(u):
        return (u.host or "localhost", u.port or 5432, u.database)

    if identity(source_url) == identity(dest_url):
        raise ValueError("Refusing to restore onto source database")
    if shutil.which("pg_restore") is None:
        raise RuntimeError("pg_restore executable is required")
    engine = engine_factory(dest_url)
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
    info = inspect_postgres_backup(settings, factory, backup_id, runner=runner)
    with read_file(settings, info["filename"]) as source:
        # Revalidate after prior inspection; a file may have changed meanwhile.
        if source.stat().st_size != info["size"] or checksum(source) != info["sha256"]:
            raise ValueError("Backup changed before restoration")
        cmd = [
            "pg_restore",
            "--exit-on-error",
            "--single-transaction",
            "--no-owner",
            "--no-privileges",
            "--dbname",
            dest_url.database,
        ]
        if dest_url.host:
            cmd += ["--host", dest_url.host]
        if dest_url.port:
            cmd += ["--port", str(dest_url.port)]
        if dest_url.username:
            cmd += ["--username", dest_url.username]
        cmd.append(str(source))
        env = dict(os.environ)
        if dest_url.password:
            env["PGPASSWORD"] = dest_url.password
        runner(cmd, check=True, timeout=3600, capture_output=True, env=env)
    return {
        **info,
        "destination_database": dest_url.database,
        "restored": True,
        "note": "Database only: artifact objects and secrets are NOT restored",
    }


def main():
    parser = argparse.ArgumentParser(description="Verify or restore a PackSphere SQLite backup to a NEW offline file")
    parser.add_argument("backup_id", type=int)
    parser.add_argument("--restore-to", help="Nonexistent SQLite destination file")
    parser.add_argument("--postgres-target-url", help="Existing, EMPTY PostgreSQL target URL, never the source DB")
    args = parser.parse_args()
    settings = Settings()
    factory = session_factory(make_engine(settings))
    if args.restore_to and args.postgres_target_url:
        parser.error("Choose one restore target")
    if args.postgres_target_url:
        report = restore_postgres_to_empty_database(settings, factory, args.backup_id, args.postgres_target_url)
    elif args.restore_to:
        report = restore_sqlite_to_new_file(settings, factory, args.backup_id, args.restore_to)
    else:
        with factory() as session:
            record = session.get(BackupRecord, args.backup_id)
            if record is None:
                raise ValueError("Backup not found")
            is_pg = record.filename.endswith(".dump")
        report = (
            inspect_postgres_backup(settings, factory, args.backup_id)
            if is_pg
            else inspect_backup(settings, factory, args.backup_id)
        )
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
