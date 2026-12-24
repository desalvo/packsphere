"""Plan or transactionally upgrade an existing r326 PostgreSQL installation."""

import argparse
import hashlib
import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
CHANGES = {
    "0011_oci_upload_owners.sql": {"oci_upload_owners": {"event_key", "intent_id", "user_id"}},
    "0012_pending_repository_publishes.sql": {
        "pending_repository_publishes": {"generation", "tenant_id", "coordinates", "previous"}
    },
    "0013_storage_integration.sql": {
        "storage_clocks": {"tenant_id", "next_hour", "byte_count", "remainder"},
        "storage_deltas": {"event_key", "tenant_id", "observed_at", "byte_count"},
    },
    "0014_account_states.sql": {
        "sftp_mounts": {"credential_id"},
        "account_states": {"user_id", "epoch", "active", "deleted"},
    },
    "0015_file_lifecycle.sql": {
        "artifact_trash": {
            "id",
            "tenant_id",
            "uploader_id",
            "name",
            "sha256",
            "size",
            "visibility",
            "reason",
            "deleted_at",
            "purge_after",
        },
        "retired_tenants": {"tenant_id", "actor_id", "retired_at"},
    },
    "0016_sandbox_events.sql": {
        "sandbox_events": {
            "id",
            "tenant_id",
            "subscription_id",
            "request_id",
            "sequence",
            "event_key",
            "payload",
            "status",
            "cycles",
            "paid_cents",
            "invoice_status",
            "received_at",
        },
    },
}


def upgrade(engine, *, apply=False, directory=MIGRATIONS):
    if engine.dialect.name != "postgresql":
        raise ValueError("An existing PostgreSQL r326 schema is required")
    with engine.begin() as conn:
        if not apply:
            conn.execute(text("SET TRANSACTION READ ONLY"))
        conn.execute(text("SET LOCAL lock_timeout='10s'"))
        conn.execute(text("SELECT pg_advisory_xact_lock(78345722)"))
        schema = inspect(conn)
        tables = set(schema.get_table_names())
        if not {"users", "tenants", "artifacts", "publication_intents", "global_jobs", "ledger_events"} <= tables:
            raise ValueError("Missing r326 tables")
        columns = {col["name"]: col["type"] for col in schema.get_columns("global_jobs")}
        if any(getattr(columns.get(key), "length", 0) != n for key, n in {"kind": 80, "payload": 65536}.items()):
            raise ValueError("Apply the r326 prerequisites through migration 0010 first")
        if apply:
            conn.execute(
                text("""CREATE TABLE IF NOT EXISTS packsphere_schema_history (
                name VARCHAR(120) PRIMARY KEY, digest VARCHAR(64) NOT NULL,
                installed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp())""")
            )
        applied = {}
        if apply or "packsphere_schema_history" in tables:
            applied = dict(conn.execute(text("SELECT name,digest FROM packsphere_schema_history")).all())
        if applied.keys() - CHANGES.keys():
            raise ValueError("Unrecognized migration history")
        plan = []
        for name, check in CHANGES.items():
            raw = (directory / name).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if name in applied:
                if applied[name] != digest or plan:
                    raise ValueError(f"Migration history mismatch at {name}")
            else:
                plan.append(name)
                if apply:
                    conn.exec_driver_sql(raw.decode("utf-8"))
                    conn.execute(
                        text("INSERT INTO packsphere_schema_history(name,digest) VALUES(:name,:digest)"),
                        {"name": name, "digest": digest},
                    )
            for table, expected in check.items():
                if apply or name in applied or table in tables:
                    inspector = inspect(conn)
                    if table not in inspector.get_table_names() or not expected <= {
                        col["name"] for col in inspector.get_columns(table)
                    }:
                        raise ValueError(f"Incompatible schema for {table}")
        return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply after backup and stopping writers")
    args = parser.parse_args()
    url = make_url(os.environ["PACKSPHERE_DATABASE_URL"])
    if url.get_backend_name() != "postgresql":
        parser.error("Expected a PostgreSQL connection")
    engine = create_engine(url.set(drivername="postgresql+psycopg"))
    try:
        plan = upgrade(engine, apply=args.apply)
        print("Applied" if args.apply else "Planned", *plan or ["none"])
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
