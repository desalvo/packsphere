"""Atomic business audit and fail-closed DR input contract."""

from unittest.mock import patch
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from packsphere.db import Base, ServerOption, AuditRecord
from packsphere import audit, recovery_readiness


def test_business_audit_rolled_back_with_business_change():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        with pytest.raises(RuntimeError):
            with db.begin():
                db.add(ServerOption(key="r260-test", value="before"))
                audit.append_in_business_transaction(
                    db, actor_id=None, action="test.change", resource="/api/test", method="POST", status_code=200
                )
                raise RuntimeError("rollback")
    with Session(engine) as db:
        assert db.get(ServerOption, "r260-test") is None
        assert db.scalar(select(AuditRecord).where(AuditRecord.action == "test.change")) is None
        db.rollback()
        with db.begin():
            db.add(ServerOption(key="r260-test", value="after"))
            audit.append_in_business_transaction(
                db, actor_id=None, action="test.change", resource="/api/test", method="POST", status_code=200
            )
    with Session(engine) as db:
        assert db.get(ServerOption, "r260-test").value == "after"
        assert db.scalar(select(AuditRecord).where(AuditRecord.action == "test.change")) is not None
    engine.dispose()


def test_expected_db_identity_rejected_before_io():
    with patch.object(recovery_readiness.recovery_set, "verify") as verify:
        with pytest.raises(ValueError, match="Invalid expected PostgreSQL"):
            recovery_readiness.assess(
                "a", "b", "c", "nonexistent", strict_activation=True, expected_postgres_database=""
            )
        verify.assert_not_called()


def test_expected_db_requires_live_connection_before_io():
    with patch.object(recovery_readiness.recovery_set, "verify") as verify:
        with pytest.raises(ValueError, match="requires a live URL"):
            recovery_readiness.assess(
                "a", "b", "c", "nonexistent", strict_activation=True, expected_postgres_database="target"
            )
        verify.assert_not_called()
