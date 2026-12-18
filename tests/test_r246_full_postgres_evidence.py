from unittest.mock import patch
import pytest
from packsphere import recovery_pg_evidence as pg

KEY = b"q" * 32


def test_full_mode_rejects_mixed_selection():
    with pytest.raises(ValueError, match="explicit table"):
        pg.snapshot("postgresql://host/db", tables=("tenants",), all_tables=True)


def test_full_mode_compares_complete_inventory():
    evidence = {
        "format": pg.FULL_FORMAT,
        "database": "src",
        "tables": {"tenants": {"rows": 1, "sha256": "a" * 64}, "custom_storage": {"rows": 0, "sha256": "e" * 64}},
    }
    signed = pg.seal(evidence, KEY)
    with patch.object(pg, "snapshot", return_value={"tables": evidence["tables"], "database": "dst"}) as snap:
        result = pg.compare(signed, "postgresql://host/dst", KEY)
        assert result["tables"] == 2
        snap.assert_called_once_with("postgresql://host/dst", all_tables=True)
    with patch.object(
        pg, "snapshot", return_value={"tables": {"tenants": evidence["tables"]["tenants"]}, "database": "dst"}
    ):
        with pytest.raises(ValueError, match="differs"):
            pg.compare(signed, "postgresql://host/dst", KEY)


def test_full_mode_rejects_invalid_inventory_even_with_valid_signature():
    for name in ("", "a" * 64):
        doc = {"format": pg.FULL_FORMAT, "database": "src", "tables": {name: {"rows": 0, "sha256": "a" * 64}}}
        with patch.object(pg, "snapshot") as snap:
            with pytest.raises(ValueError, match="table"):
                pg.compare(pg.seal(doc, KEY), "postgresql://host/dst", KEY)
            snap.assert_not_called()


def test_full_mode_signature_checked_before_network():
    doc = {"format": pg.FULL_FORMAT, "database": "src", "tables": {"extra": {"rows": 0, "sha256": "a" * 64}}}
    signed = pg.seal(doc, KEY)
    signed["evidence"]["tables"]["extra"]["rows"] = 7
    with patch.object(pg, "snapshot") as snap:
        with pytest.raises(ValueError, match="authentication failed"):
            pg.compare(signed, "postgresql://host/dst", KEY)
        snap.assert_not_called()
