"""Independent, read-only PostgreSQL reachability and application schema gate.

This checks a live destination; it deliberately cannot prove equivalence with a
backup without an independently produced transactional database manifest.
"""

from __future__ import annotations


def _database_url(url):
    """Use the packaged psycopg driver for implicit PostgreSQL URLs."""
    if not isinstance(url, str) or not url.startswith(
        ("postgresql://", "postgresql+psycopg://", "postgresql+psycopg2://")
    ):
        raise ValueError("A PostgreSQL destination URL is required")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def verify_destination(url: str, *, expected_database: str | None = None) -> dict:
    url = _database_url(url)
    if expected_database is not None and (
        not isinstance(expected_database, str) or not expected_database or len(expected_database) > 63
    ):
        raise ValueError("Invalid expected PostgreSQL database name")
    from sqlalchemy import create_engine, text

    engine = create_engine(url, connect_args={"connect_timeout": 5}, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            # PostgreSQL read-only transaction: no schema or data mutation.
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            row = connection.execute(text("SELECT current_database(), pg_is_in_recovery()")).one()
            database, standby = row[0], row[1]
            if expected_database is not None and database != expected_database:
                raise ValueError("PostgreSQL destination database identity mismatch")
            if standby is not False:
                raise ValueError("PostgreSQL destination is in recovery or its state is uncertain")
            # The checks below deliberately validate presence only, not contents.
            required = ("tenants", "users", "artifacts", "ledger_events")
            # Use PostgreSQL catalog lookup to avoid arbitrary SQL interpolation.
            names = (
                connection.execute(
                    text("""
                SELECT c.relname FROM pg_catalog.pg_class c
                JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = ANY(current_schemas(false))
                  AND c.relkind IN ('r','p')
            """)
                )
                .scalars()
                .all()
            )
            existing = set(names)
            missing = sorted(set(required) - existing)
            if missing:
                raise ValueError("PostgreSQL destination missing required PackSphere tables: " + ", ".join(missing))
            return {
                "database": database,
                "primary": True,
                "required_tables_present": True,
                "mode": "live-read-only",
                "content_equivalence_verified": False,
            }
    finally:
        engine.dispose()
