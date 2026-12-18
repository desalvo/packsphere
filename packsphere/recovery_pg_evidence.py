"""Read-only PostgreSQL logical-content evidence for isolated DR rehearsal.

Create the reference evidence against a *quiesced source snapshot* and compare it
with the restored destination. This is deliberately separate from activation.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path

TABLES = ("tenants", "users", "artifacts", "ledger_events")
FORMAT = "packsphere-postgres-content-v1"
FULL_FORMAT = "packsphere-postgres-content-v2"
SCHEMA_FORMAT = "packsphere-postgres-content-v3"
MAX_SCHEMA_ENTRIES = 16384
MAX_TABLES = 512


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def snapshot(url, *, tables=TABLES, all_tables=False, include_schema=False):
    """Stream canonical JSON rows in a single repeatable-read, read-only transaction."""
    from .recovery_postgres import _database_url

    url = _database_url(url)
    if include_schema and not all_tables:
        raise ValueError("Schema inventory requires all-tables mode")
    if all_tables:
        if tables != TABLES:
            raise ValueError("Cannot combine all-tables mode with an explicit table selection")
    elif not tables or len(tables) != len(set(tables)) or any(t not in TABLES for t in tables):
        raise ValueError("Unsupported or duplicated table in content evidence")
    from sqlalchemy import create_engine

    engine = create_engine(url, connect_args={"connect_timeout": 5}, pool_pre_ping=True)
    try:
        raw = engine.raw_connection()
        try:
            cursor = raw.cursor()
            try:
                cursor.execute("BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                cursor.execute("SELECT current_database()")
                database = cursor.fetchone()[0]
                if all_tables:
                    cursor.execute(
                        "SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public' ORDER BY tablename COLLATE \"C\""
                    )
                    tables = tuple(row[0] for row in cursor.fetchall())
                    if (
                        not tables
                        or len(tables) > MAX_TABLES
                        or any(not isinstance(t, str) or not t or len(t) > 63 for t in tables)
                    ):
                        raise ValueError("Invalid application table inventory")
                results = {}
                for table in sorted(tables):
                    # Identifiers come from the allowlist or PostgreSQL catalog.
                    # Quoted identifiers are mandatory for names discovered from PostgreSQL.
                    quoted = '"' + table.replace('"', '""') + '"'
                    cursor.execute(
                        f'SELECT row_to_json(t)::text AS payload FROM public.{quoted} t ORDER BY payload COLLATE "C"'  # noqa: S608 - quoted, escaped catalog or allowlisted identifier
                    )
                    digest = hashlib.sha256()
                    count = 0
                    while True:
                        rows = cursor.fetchmany(512)
                        if not rows:
                            break
                        for (payload,) in rows:
                            if not isinstance(payload, str):
                                raise ValueError("Invalid PostgreSQL evidence row")
                            digest.update(payload.encode("utf-8") + b"\n")
                            count += 1
                    results[table] = {"rows": count, "sha256": digest.hexdigest()}
                result = {
                    "format": SCHEMA_FORMAT if include_schema else (FULL_FORMAT if all_tables else FORMAT),
                    "database": database,
                    "tables": results,
                }
                if include_schema:
                    # Include column structure and sequence state in the same MVCC snapshot.
                    # This is logical reconciliation, not a substitute for physical WAL recovery.
                    cursor.execute(
                        "SELECT table_name, column_name, ordinal_position, data_type, udt_schema, udt_name, is_nullable, column_default, is_identity, identity_generation, is_generated, generation_expression FROM information_schema.columns WHERE table_schema = 'public' ORDER BY table_name COLLATE \"C\", ordinal_position"
                    )
                    columns = cursor.fetchall()
                    if len(columns) > MAX_SCHEMA_ENTRIES:
                        raise ValueError("PostgreSQL column inventory exceeds limit")
                    described = {t: [] for t in tables}
                    for record in columns:
                        if record[0] not in described:
                            raise ValueError("Unexpected column inventory table")
                        described[record[0]].append(list(record[1:]))
                    if any(not values for values in described.values()):
                        raise ValueError("Incomplete column inventory")
                    cursor.execute(
                        "SELECT sequencename, data_type, start_value, min_value, max_value, increment_by, cycle, cache_size, last_value FROM pg_catalog.pg_sequences WHERE schemaname = 'public' ORDER BY sequencename COLLATE \"C\""
                    )
                    sequences = cursor.fetchall()
                    if len(sequences) > MAX_TABLES:
                        raise ValueError("PostgreSQL sequence inventory exceeds limit")
                    result["columns"] = described
                    result["sequences"] = {row[0]: list(row[1:]) for row in sequences}
                raw.rollback()  # never commit a DR validation transaction
                return result
            finally:
                cursor.close()
        finally:
            raw.close()
    finally:
        engine.dispose()


def _validate_schema_evidence(evidence, tables):
    columns, sequences = evidence["columns"], evidence["sequences"]
    if not isinstance(columns, dict) or set(columns) != set(tables):
        raise ValueError("Invalid column inventory")
    if sum(len(v) for v in columns.values() if isinstance(v, list)) > MAX_SCHEMA_ENTRIES:
        raise ValueError("Column inventory exceeds limit")
    for items in columns.values():
        if (
            not isinstance(items, list)
            or not items
            or any(
                not isinstance(row, list)
                or len(row) != 11
                or not isinstance(row[0], str)
                or not row[0]
                or type(row[1]) is not int
                or row[1] <= 0
                or any(value is not None and type(value) not in (str, int) for value in row)
                for row in items
            )
        ):
            raise ValueError("Invalid column inventory")
    if (
        not isinstance(sequences, dict)
        or len(sequences) > MAX_TABLES
        or any(
            not isinstance(name, str)
            or not name
            or len(name) > 63
            or not isinstance(values, list)
            or len(values) != 8
            or type(values[0]) is not str
            or any(type(values[i]) is not int for i in (1, 2, 3, 4, 6))
            or type(values[5]) is not bool
            or (values[7] is not None and type(values[7]) is not int)
            for name, values in sequences.items()
        )
    ):
        raise ValueError("Invalid sequence inventory")


def seal(evidence, key: bytes):
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("HMAC key must have at least 32 bytes")
    payload = _canonical(evidence)
    return {"evidence": evidence, "hmac_sha256": hmac.new(key, payload, hashlib.sha256).hexdigest()}


def compare(sealed, destination_url, key: bytes, *, require_database_match=False):
    if not isinstance(sealed, dict) or set(sealed) != {"evidence", "hmac_sha256"}:
        raise ValueError("Malformed PostgreSQL evidence envelope")
    expected = sealed["evidence"]
    if (
        not isinstance(expected, dict)
        or expected.get("format") not in (FORMAT, FULL_FORMAT, SCHEMA_FORMAT)
        or set(expected)
        != (
            {"format", "database", "tables", "columns", "sequences"}
            if expected.get("format") == SCHEMA_FORMAT
            else {"format", "database", "tables"}
        )
    ):
        raise ValueError("Malformed PostgreSQL evidence")
    # Require the full legacy inventory when an old v1 proof is presented.
    # Otherwise a signed-but-truncated v1 payload could silently skip core tables.
    if not isinstance(expected["database"], str) or not expected["database"]:
        raise ValueError("Invalid source database")
    tables = expected["tables"]
    if (
        not isinstance(tables, dict)
        or not tables
        or len(tables) > MAX_TABLES
        or any(
            not isinstance(t, str) or not t or len(t) > 63 or (expected["format"] == FORMAT and t not in TABLES)
            for t in tables
        )
    ):
        raise ValueError("Invalid table selection")
    if expected["format"] == FORMAT and set(tables) != set(TABLES):
        raise ValueError("Incomplete legacy PostgreSQL inventory")
    for row in tables.values():
        if (
            not isinstance(row, dict)
            or set(row) != {"rows", "sha256"}
            or type(row["rows"]) is not int
            or row["rows"] < 0
            or not isinstance(row["sha256"], str)
            or len(row["sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in row["sha256"])
        ):
            raise ValueError("Invalid table evidence")
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("HMAC key must have at least 32 bytes")
    signature = sealed["hmac_sha256"]
    if (
        not isinstance(signature, str)
        or len(signature) != 64
        or not hmac.compare_digest(signature, hmac.new(key, _canonical(expected), hashlib.sha256).hexdigest())
    ):
        raise ValueError("PostgreSQL evidence authentication failed")
    if expected["format"] == SCHEMA_FORMAT:
        _validate_schema_evidence(expected, tables)
        observed = snapshot(destination_url, all_tables=True, include_schema=True)
    elif expected["format"] == FULL_FORMAT:
        observed = snapshot(destination_url, all_tables=True)
    else:
        observed = snapshot(destination_url, tables=tuple(tables))
    if require_database_match and expected["database"] != observed["database"]:
        raise ValueError("PostgreSQL destination database name mismatch")
    if observed["tables"] != tables:
        raise ValueError("PostgreSQL restored content differs from signed source snapshot")
    if expected["format"] == SCHEMA_FORMAT and (
        observed["columns"] != expected["columns"] or observed["sequences"] != expected["sequences"]
    ):
        raise ValueError("PostgreSQL restored schema or sequence state differs from signed source snapshot")
    return {
        "content_equivalence_verified": True,
        "schema_equivalence_verified": expected["format"] == SCHEMA_FORMAT,
        "tables": len(tables),
        "rows": sum(t["rows"] for t in tables.values()),
        "destination_database": observed["database"],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description="Authenticated read-only PostgreSQL recovery content comparison")
    sub = p.add_subparsers(dest="action", required=True)
    for action in ("capture", "verify"):
        cmd = sub.add_parser(action)
        cmd.add_argument("database_url")
        cmd.add_argument("evidence_file")
        cmd.add_argument("--hmac-key-file", required=True)
    sub.choices["capture"].add_argument(
        "--all-tables", action="store_true", help="Capture all public application tables (v2)"
    )
    sub.choices["capture"].add_argument(
        "--include-schema",
        action="store_true",
        help="Capture all public tables, column definitions and sequence state (v3)",
    )
    sub.choices["verify"].add_argument("--require-database-match", action="store_true")
    args = p.parse_args(argv)
    try:
        from .recovery_set import _key_material

        key = _key_material(args.hmac_key_file)
        if args.action == "capture":
            output = seal(
                snapshot(
                    args.database_url,
                    all_tables=args.all_tables or args.include_schema,
                    include_schema=args.include_schema,
                ),
                key,
            )
            # Exclusive creation: never overwrite an existing signed artifact.
            fd = os.open(args.evidence_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(_canonical(output) + b"\n")
            print(json.dumps({"captured": True, "tables": len(output["evidence"]["tables"])}))
        else:
            from .recovery_set import _read_pinned

            def unique_pairs(pairs):
                result = {}
                for name, value in pairs:
                    if name in result:
                        raise ValueError("Duplicate evidence JSON key")
                    result[name] = value
                return result

            data = json.loads(
                _read_pinned(Path(args.evidence_file), maximum=65536),
                object_pairs_hook=unique_pairs,
                parse_constant=lambda c: (_ for _ in ()).throw(ValueError("Nonfinite JSON value")),
            )
            print(json.dumps(compare(data, args.database_url, key, require_database_match=args.require_database_match)))
        return 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        p.exit(2, f"PostgreSQL content check failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
