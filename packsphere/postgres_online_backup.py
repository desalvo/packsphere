"""Consistent online PostgreSQL custom-format backup, independent of S3.

pg_dump uses one MVCC transaction snapshot. This intentionally does NOT
certify a cross-system snapshot with POSIX files or S3 objects.
"""

from __future__ import annotations
import os
import stat
import subprocess
from pathlib import Path


class OnlineBackupError(RuntimeError):
    pass


def create(destination, *, database_url=None, pg_dump="pg_dump", timeout=3600, runner=subprocess.run):
    """Create a private durable pg_dump archive; refuse existing destinations.

    Credentials should come from standard libpq environment mechanisms (e.g.
    PGPASSFILE); they must not appear in argv. A PostgreSQL URL with a password
    embedded is intentionally refused. Never report an unfinished dump as valid.
    """
    if type(timeout) is not int or timeout < 1 or timeout > 86400:
        raise ValueError("timeout must be 1..86400 seconds")
    if not isinstance(pg_dump, str) or not pg_dump or "/" in pg_dump:
        raise ValueError("pg_dump must be an executable name")
    if database_url is not None:
        from urllib.parse import urlsplit

        parsed = urlsplit(database_url)
        if parsed.scheme not in ("postgresql", "postgres") or parsed.password is not None:
            raise ValueError("Use a PostgreSQL URL without embedded credentials")
    target = Path(destination).absolute()
    parent = target.parent
    if not parent.is_dir() or parent.is_symlink() or target.exists() or target.is_symlink():
        raise OnlineBackupError("Destination must be new under a real directory")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OnlineBackupError("Invalid output file")
        # pg_dump writes to stdout; never pass credentials in argv and never use shell.
        argv = [pg_dump, "--format=custom", "--no-password"]
        if database_url:
            argv.extend(["--dbname", database_url])
        with os.fdopen(fd, "wb", closefd=False) as output:
            try:
                result = runner(argv, stdout=output, stderr=subprocess.PIPE, timeout=timeout, check=False)
            except (subprocess.TimeoutExpired, OSError) as exc:
                raise OnlineBackupError("PostgreSQL online backup did not complete") from exc
            if result.returncode != 0:
                raise OnlineBackupError("pg_dump failed; incomplete archive discarded")
            output.flush()
            os.fsync(output.fileno())
        if os.fstat(fd).st_size < 5:
            raise OnlineBackupError("Empty PostgreSQL backup")
        read_fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            if os.fstat(read_fd).st_ino != os.fstat(fd).st_ino or os.read(read_fd, 5) != b"PGDMP":
                raise OnlineBackupError("Invalid pg_dump custom archive header")
        finally:
            os.close(read_fd)
        parent_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
        return {
            "complete": True,
            "format": "postgresql-custom",
            "path": str(target),
            "database_consistent": True,
            "s3_posix_consistent": False,
            "bytes": os.fstat(fd).st_size,
        }
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    finally:
        os.close(fd)


def restore(
    archive,
    *,
    target_database_url,
    pg_restore="pg_restore",
    timeout=3600,
    runner=subprocess.run,
    allow_existing=False,
    psql="psql",
):
    """Restore a custom-format backup to an explicitly named target database.

    By default, pg_restore creates a *new* database from the archive. This
    intentionally refuses --clean/--if-exists and never performs an implicit
    in-place overwrite or application restart. A DBA must independently verify
    target isolation, access and application readiness before activation.
    """
    if type(timeout) is not int or not 1 <= timeout <= 86400:
        raise ValueError("timeout must be 1..86400 seconds")
    if not isinstance(pg_restore, str) or not pg_restore or "/" in pg_restore:
        raise ValueError("pg_restore must be an executable name")
    if not isinstance(target_database_url, str):
        raise ValueError("Explicit destination database URL is required")
    from urllib.parse import urlsplit

    parsed = urlsplit(target_database_url)
    if (
        parsed.scheme not in ("postgresql", "postgres")
        or parsed.password is not None
        or not parsed.hostname
        or not parsed.path.strip("/")
    ):
        raise ValueError("Explicit password-free target PostgreSQL URL required")
    if not allow_existing and (not isinstance(psql, str) or not psql or "/" in psql):
        raise ValueError("psql must be an executable name")
    source = Path(archive).absolute()
    if source.is_symlink() or not source.is_file():
        raise OnlineBackupError("Backup must be a regular non-symlink file")
    fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size < 5 or os.read(fd, 5) != b"PGDMP":
            raise OnlineBackupError("Invalid custom-format PostgreSQL backup")
        # No TOCTOU re-open of a mutable pathname: use the retained descriptor.
        # pg_restore itself accepts a file argument, so /proc/self/fd lets it
        # consume exactly this opened inode on Linux.
        proc_fd = f"/proc/self/fd/{fd}"
        if not Path(proc_fd).exists():
            raise OnlineBackupError("Secure descriptor-based restore requires Linux procfs")

        def invoke(argv):
            try:
                return runner(
                    argv, stderr=subprocess.PIPE, stdout=subprocess.PIPE, timeout=timeout, check=False, pass_fds=(fd,)
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise OnlineBackupError("PostgreSQL restore command failed") from exc

        verify = invoke([pg_restore, "--list", proc_fd])
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ):
            raise OnlineBackupError("Backup changed during inspection")
        if verify.returncode != 0:
            raise OnlineBackupError("PostgreSQL archive inspection failed")
        # A destination that already contains application relations is never safe to
        # reuse implicitly. Query PostgreSQL itself before attempting the restore.
        # This is a preflight, not a substitute for isolating the target from writers.
        if not allow_existing:
            check_sql = (
                "SELECT CASE WHEN EXISTS (SELECT 1 FROM pg_catalog.pg_class c "
                "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname NOT IN ('pg_catalog','information_schema') "
                "AND n.nspname NOT LIKE 'pg_toast%' "
                "AND c.relkind IN ('r','p','v','m','S','f')) "
                "THEN 'NONEMPTY' ELSE 'EMPTY' END"
            )
            check = invoke(
                [
                    psql,
                    "--no-psqlrc",
                    "--no-password",
                    "--tuples-only",
                    "--no-align",
                    "--set",
                    "ON_ERROR_STOP=1",
                    "--dbname",
                    target_database_url,
                    "--command",
                    check_sql,
                ]
            )
            if check.returncode != 0 or check.stdout.strip() != b"EMPTY":
                raise OnlineBackupError("Target database must be empty and readable before restore")
        # --create would restore to the database name embedded in the archive;
        # NEVER enable that here. The caller controls the target via --dbname.
        command = [
            pg_restore,
            "--exit-on-error",
            "--single-transaction",
            "--no-owner",
            "--no-privileges",
            "--dbname",
            target_database_url,
            proc_fd,
        ]
        result = invoke(command)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ):
            raise OnlineBackupError("Backup changed during restore; destination must be quarantined")
        if result.returncode != 0:
            raise OnlineBackupError("Restore failed; destination must be inspected before retry")
        return {
            "complete": True,
            "source": str(source),
            "target": parsed.hostname,
            "database": parsed.path.lstrip("/"),
            "automatic_activation": False,
            "cross_system_consistency": False,
        }
    finally:
        os.close(fd)


def inspect(archive, *, pg_restore="pg_restore", timeout=120, runner=subprocess.run):
    """Validate a custom archive with the real pg_restore table-of-contents reader.

    This never connects to a database or mutates a service.
    """
    if type(timeout) is not int or not 1 <= timeout <= 86400:
        raise ValueError("timeout must be 1..86400 seconds")
    if not isinstance(pg_restore, str) or not pg_restore or "/" in pg_restore:
        raise ValueError("pg_restore must be an executable name")
    source = Path(archive).absolute()
    if source.is_symlink() or not source.is_file():
        raise OnlineBackupError("Backup must be a regular non-symlink file")
    fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size < 5 or os.read(fd, 5) != b"PGDMP":
            raise OnlineBackupError("Invalid custom-format PostgreSQL backup")
        proc_fd = f"/proc/self/fd/{fd}"
        if not Path(proc_fd).exists():
            raise OnlineBackupError("Secure archive inspection requires Linux procfs")
        try:
            result = runner(
                [pg_restore, "--list", proc_fd],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                check=False,
                pass_fds=(fd,),
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise OnlineBackupError("PostgreSQL archive inspection did not complete") from exc
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ):
            raise OnlineBackupError("Backup changed during inspection")
        if result.returncode != 0:
            raise OnlineBackupError("PostgreSQL archive inspection failed")
        return {
            "valid": True,
            "format": "postgresql-custom",
            "bytes": before.st_size,
            "path": str(source),
            "database_connected": False,
        }
    finally:
        os.close(fd)


def main(argv=None):
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="PostgreSQL online database backup, inspect and isolated restore (not cross-system consistent)"
    )
    sub = parser.add_subparsers(dest="operation")
    for name in ("backup", "inspect", "restore"):
        command = sub.add_parser(name)
        command.add_argument("archive")
        command.add_argument("--timeout", type=int, default=3600)
        if name == "backup":
            command.add_argument("--database-url", default=None)
        elif name == "restore":
            command.add_argument("--target-database-url", required=True)
            command.add_argument(
                "--allow-existing",
                action="store_true",
                help="Explicitly bypass empty-target preflight (unsafe on populated databases)",
            )
    # Keep original r156 command: python -m packsphere.postgres_online_backup FILE
    args_in = list(argv) if argv is not None else __import__("sys").argv[1:]
    if args_in and args_in[0] not in ("backup", "inspect", "restore", "-h", "--help"):
        args_in.insert(0, "backup")
    args = parser.parse_args(args_in)
    if args.operation is None:
        parser.error("Specify backup, inspect or restore")
    if args.operation == "backup":
        result = create(args.archive, database_url=args.database_url, timeout=args.timeout)
    elif args.operation == "inspect":
        result = inspect(args.archive, timeout=args.timeout)
    else:
        result = restore(
            args.archive,
            target_database_url=args.target_database_url,
            timeout=args.timeout,
            allow_existing=args.allow_existing,
        )
    print(json.dumps(result, sort_keys=True))
    return result


if __name__ == "__main__":
    main()
