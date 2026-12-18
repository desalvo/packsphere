"""Stable audit reconciliation and strict DR database identity regression."""

import json
from unittest.mock import patch
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base
from packsphere import audit, recovery_readiness as dr


def test_unresolved_intents_pagination_is_bounded_and_stable():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for key in ("a", "b", "c"):
            audit.event(
                db,
                actor_id=None,
                action="security.preflight",
                resource="/api/<resource>",
                method="POST",
                status_code=200,
                request_id=key + ":intent",
            )
        first = audit.unresolved_intents(db, limit=1)
        assert first["count"] == 1 and first["has_more"] is True
        assert first["watermark"] == 3
        audit.event(
            db,
            actor_id=None,
            action="security.preflight",
            resource="/api/<resource>",
            method="POST",
            status_code=200,
            request_id="d:intent",
        )
        second = audit.unresolved_intents(db, limit=1, after_id=first["next_after_id"], through_id=first["watermark"])
        third = audit.unresolved_intents(db, limit=1, after_id=second["next_after_id"], through_id=first["watermark"])
        assert [x["request_id"] for x in first["events"] + second["events"] + third["events"]] == [
            "a:intent",
            "b:intent",
            "c:intent",
        ]
        assert third["has_more"] is False
        assert audit.unresolved_intents(db, after_id=3, through_id=3)["count"] == 0
    engine.dispose()


@pytest.mark.parametrize("kwargs", [{"after_id": True}, {"after_id": -1}, {"through_id": False}, {"through_id": -3}])
def test_unresolved_cursor_rejects_invalid_types(kwargs):
    with pytest.raises(ValueError, match="cursor"):
        audit.unresolved_intents(None, **kwargs)


def test_strict_dr_rejects_different_database_identity_before_remote_compare(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    evidence = tmp_path / "evidence.json"
    evidence.write_text(
        json.dumps(
            {
                "evidence": {
                    "format": dr.recovery_pg_evidence.SCHEMA_FORMAT,
                    "database": "unexpected",
                    "tables": {"tenants": {"rows": 1, "sha256": "0" * 64}},
                    "columns": {},
                    "sequences": {},
                },
                "hmac_sha256": "0" * 64,
            }
        )
    )
    key = tmp_path / "key"
    key.write_bytes(b"z" * 32)
    key.chmod(0o600)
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
        with pytest.raises(ValueError, match="database identity mismatch"):
            dr.assess(
                "a",
                "b",
                "c",
                stage,
                strict_activation=True,
                s3_client=object(),
                s3_bucket="b",
                postgres_url="postgresql://dummy/db",
                expected_postgres_database="db",
                postgres_content_evidence=evidence,
                postgres_content_key_file=key,
                hmac_key_file=key,
            )
        compare.assert_not_called()
