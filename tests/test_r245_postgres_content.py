import copy
from unittest.mock import patch
import pytest
from packsphere import recovery_pg_evidence as pg

KEY = b"k" * 32
REF = {
    "format": pg.FORMAT,
    "database": "source",
    "tables": {name: {"rows": 2, "sha256": "a" * 64} for name in pg.TABLES},
}


def test_roundtrip_and_drift():
    packet = pg.seal(copy.deepcopy(REF), KEY)
    with patch.object(pg, "snapshot", return_value={"database": "restored", "tables": REF["tables"]}):
        assert pg.compare(packet, "postgresql://localhost/restored", KEY)["content_equivalence_verified"]
        with pytest.raises(ValueError, match="name mismatch"):
            pg.compare(packet, "postgresql://localhost/restored", KEY, require_database_match=True)
    with patch.object(
        pg, "snapshot", return_value={"database": "restored", "tables": {"tenants": {"rows": 3, "sha256": "b" * 64}}}
    ):
        with pytest.raises(ValueError, match="differs"):
            pg.compare(packet, "postgresql://localhost/restored", KEY)


def test_signature_validation_precedes_connection():
    packet = pg.seal(copy.deepcopy(REF), KEY)
    packet["evidence"]["tables"]["tenants"]["rows"] = 4
    with patch.object(pg, "snapshot") as snapshot:
        with pytest.raises(ValueError, match="authentication failed"):
            pg.compare(packet, "postgresql://localhost/restored", KEY)
        snapshot.assert_not_called()


def test_schema_refuses_untrusted_tables_and_boolean_counts():
    for bad in ({"users": {"rows": True, "sha256": "a" * 64}}, {"unknown": {"rows": 1, "sha256": "a" * 64}}):
        ref = copy.deepcopy(REF)
        ref["tables"] = bad
        with pytest.raises(ValueError):
            pg.compare(pg.seal(ref, KEY), "postgresql://localhost/x", KEY)


def test_capture_requires_valid_url_and_allowlist():
    with pytest.raises(ValueError):
        pg.snapshot("sqlite:///x")
    with pytest.raises(ValueError):
        pg.snapshot("postgresql://a/b", tables=("bad",))


def test_readiness_content_gate_fails_closed(tmp_path):
    from packsphere import recovery_readiness

    root = tmp_path / "stage"
    root.mkdir()
    with (
        patch.object(recovery_readiness.recovery_set, "verify", return_value={"bundle_sha256": "x", "s3_objects": 0}),
        patch.object(
            recovery_readiness.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}
        ),
    ):
        with pytest.raises(ValueError, match="content evidence is required"):
            recovery_readiness.assess("a", "b", "c", root, require_postgres_content=True)
        with (
            patch.object(recovery_readiness.recovery_postgres, "verify_destination", return_value={"primary": True}),
            patch.object(
                recovery_readiness.recovery_pg_evidence, "compare", return_value={"content_equivalence_verified": True}
            ),
            patch.object(
                recovery_readiness.recovery_set, "_read_pinned", return_value=pg._canonical(pg.seal(REF, KEY))
            ),
            patch.object(recovery_readiness.recovery_set, "_key_material", return_value=KEY),
        ):
            result = recovery_readiness.assess(
                "a",
                "b",
                "c",
                root,
                postgres_url="postgresql://a/b",
                postgres_content_evidence="ref",
                postgres_content_key_file="key",
                require_postgres_content=True,
                require_live_postgres=True,
                s3_verified=True,
                secrets_verified=True,
                writers_stopped=True,
                operator_approved=True,
            )
            assert result["ready_for_manual_activation"]
            assert result["postgres_content_equivalence_verified"]
