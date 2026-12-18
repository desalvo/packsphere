"""Bounded unresolved intent inspection and fail-closed DR v3 inventory."""

from datetime import datetime, timezone
from unittest.mock import patch
import pytest
from packsphere import audit, recovery_readiness as dr
from packsphere.db import AuditRecord


def test_audit_unresolved_argument_validation():
    for bad in (True, 0, 1001, "5"):
        with pytest.raises(ValueError):
            audit.unresolved_intents(None, limit=bad)
    with pytest.raises(ValueError):
        audit.unresolved_intents(None, before=datetime(2026, 1, 1))


def test_audit_unresolved_resolves_outcome_in_sql():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from packsphere.db import Base

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        audit.event(
            db,
            actor_id=None,
            action="security.preflight",
            resource="/api/<resource>",
            method="POST",
            status_code=200,
            request_id="a:intent",
        )
        audit.event(
            db,
            actor_id=None,
            action="security.preflight",
            resource="/api/<resource>",
            method="POST",
            status_code=200,
            request_id="b:intent",
        )
        audit.event(
            db,
            actor_id=None,
            action="api.post",
            resource="/api/<resource>",
            method="POST",
            status_code=201,
            request_id="a:outcome",
        )
        result = audit.unresolved_intents(db)
        assert result["count"] == 1
        assert result["events"][0]["request_id"] == "b:intent"
        assert audit.unresolved_intents(db, before=datetime(2020, 1, 1, tzinfo=timezone.utc))["count"] == 0


def test_strict_dr_rejects_invalid_v3_inventory(tmp_path):
    import json

    stage = tmp_path / "stage"
    stage.mkdir()
    key = tmp_path / "key"
    key.write_bytes(b"x" * 32)
    key.chmod(0o600)
    evidence = tmp_path / "evidence"
    evidence.write_text(
        json.dumps(
            {
                "evidence": {
                    "format": "packsphere-postgres-content-v3",
                    "database": "db",
                    "tables": {"tenants": {"rows": 1, "sha256": "0" * 64}},
                    "columns": {},
                    "sequences": {},
                },
                "hmac_sha256": "0" * 64,
            }
        )
    )
    with (
        patch.object(dr.recovery_set, "verify", return_value={"bundle_sha256": "a", "s3_objects": 0}),
        patch.object(dr.recovery_run, "verify_staged", return_value={"database_imported_recorded": True}),
        patch.object(
            dr.s3_recovery,
            "verify_target_s3",
            return_value={"complete": True, "missing": 0, "unexpected": 0, "verified": 0},
        ),
        patch.object(dr.recovery_postgres, "verify_destination", return_value={"primary": True}),
        patch.object(dr.recovery_pg_evidence, "compare") as compare,
    ):
        with pytest.raises(ValueError, match="column inventory"):
            dr.assess(
                "a",
                "b",
                "c",
                stage,
                strict_activation=True,
                s3_client=object(),
                s3_bucket="bucket",
                postgres_url="postgresql://dummy/db",
                postgres_content_evidence=evidence,
                postgres_content_key_file=key,
                hmac_key_file=key,
            )
        compare.assert_not_called()
