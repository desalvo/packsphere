"""Recovery accepts deployment URLs and rejects malformed evidence before I/O."""

from unittest.mock import MagicMock, patch

import pytest

from packsphere import recovery_pg_evidence as pg, recovery_postgres as live


@pytest.mark.parametrize(
    "prefix,driver",
    [
        ("postgresql", "postgresql+psycopg"),
        ("postgresql+psycopg", "postgresql+psycopg"),
        ("postgresql+psycopg2", "postgresql+psycopg2"),
    ],
)
def test_snapshot_uses_selected_driver_and_readonly_transaction(prefix, driver):
    engine = MagicMock()
    cursor = engine.raw_connection.return_value.cursor.return_value
    cursor.fetchone.return_value = ("db",)
    cursor.fetchmany.return_value = []
    with patch("sqlalchemy.create_engine", return_value=engine) as create:
        result = pg.snapshot(prefix + "://user:secret@host/db")
    assert create.call_args.args[0] == driver + "://user:secret@host/db"
    assert result["tables"].keys() == set(pg.TABLES)
    assert cursor.execute.call_args_list[0].args[0] == "BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
    engine.raw_connection.return_value.rollback.assert_called_once()
    engine.dispose.assert_called_once()


def test_destination_accepts_compose_driver():
    engine = MagicMock()
    conn = engine.connect.return_value.__enter__.return_value
    conn.execute.return_value.one.return_value = ("db", False)
    conn.execute.return_value.scalars.return_value.all.return_value = list(pg.TABLES)
    with patch("sqlalchemy.create_engine", return_value=engine) as create:
        assert live.verify_destination("postgresql+psycopg://host/db")["primary"]
    assert create.call_args.args[0] == "postgresql+psycopg://host/db"
    conn.exec_driver_sql.assert_called_once_with("SET TRANSACTION READ ONLY")
    engine.dispose.assert_called_once()


@pytest.mark.parametrize("tables", [None, 42, True, [], "tenants"])
def test_malformed_legacy_inventory_fails_before_connection(tables):
    key = b"k" * 32
    packet = pg.seal({"format": pg.FORMAT, "database": "db", "tables": tables}, key)
    with patch.object(pg, "snapshot") as snapshot:
        with pytest.raises(ValueError, match="table selection"):
            pg.compare(packet, "postgresql+psycopg://host/db", key)
        snapshot.assert_not_called()


def test_signed_truncated_legacy_inventory_remains_rejected():
    key = b"k" * 32
    packet = pg.seal(
        {"format": pg.FORMAT, "database": "db", "tables": {"tenants": {"rows": 0, "sha256": "a" * 64}}}, key
    )
    with patch.object(pg, "snapshot") as snapshot:
        with pytest.raises(ValueError, match="Incomplete legacy"):
            pg.compare(packet, "postgresql://host/db", key)
        snapshot.assert_not_called()
