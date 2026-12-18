import pytest
from unittest.mock import patch
from packsphere import recovery_pg_evidence as pg

KEY = b"x" * 32
COLUMNS = {
    "things": [
        [
            "id",
            1,
            "integer",
            "pg_catalog",
            "int4",
            "NO",
            "nextval('things_id_seq'::regclass)",
            "NO",
            None,
            "NEVER",
            None,
        ]
    ]
}
SEQUENCES = {"things_id_seq": ["bigint", 1, 1, 9223372036854775807, 1, False, 1, 5]}
BASE = {
    "format": pg.SCHEMA_FORMAT,
    "database": "db",
    "tables": {"things": {"rows": 2, "sha256": "a" * 64}},
    "columns": COLUMNS,
    "sequences": SEQUENCES,
}


def test_v3_roundtrip():
    with patch.object(pg, "snapshot", return_value=BASE) as mock:
        result = pg.compare(pg.seal(BASE, KEY), "postgresql://x/y", KEY)
    assert result["schema_equivalence_verified"] is True
    mock.assert_called_once_with("postgresql://x/y", all_tables=True, include_schema=True)


@pytest.mark.parametrize(
    "change",
    [
        {"columns": {"things": []}},
        {"columns": {"else": COLUMNS["things"]}},
        {"sequences": {"things_id_seq": ["bad"]}},
        {"sequences": {"things_id_seq": [True] * 8}},
    ],
)
def test_v3_invalid_inventory(change):
    evidence = {**BASE, **change}
    with pytest.raises(ValueError):
        pg.compare(pg.seal(evidence, KEY), "postgresql://x/y", KEY)


def test_v3_mismatch_fail_closed():
    changed = {**BASE, "sequences": {**SEQUENCES, "new_seq": ["bigint", 1, 1, 10, 1, False, 1, 1]}}
    with patch.object(pg, "snapshot", return_value=changed):
        with pytest.raises(ValueError, match="schema or sequence"):
            pg.compare(pg.seal(BASE, KEY), "postgresql://x/y", KEY)


def test_v3_rejects_unauthed_mutation():
    sealed = pg.seal(BASE, KEY)
    sealed["evidence"] = {**BASE, "sequences": {}}
    with pytest.raises(ValueError, match="authentication"):
        pg.compare(sealed, "postgresql://x/y", KEY)


def test_v3_requires_full_inventory():
    with pytest.raises(ValueError, match="requires all-tables"):
        pg.snapshot("postgresql://x/y", include_schema=True)
