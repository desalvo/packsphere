"""Regression checks for three cross-cutting reliability boundaries."""

import pytest
from unittest.mock import Mock
from packsphere import jobqueue, audit, recovery_pg_evidence as pg


class FailingDB:
    def __init__(self):
        self.rollbacks = 0

    def scalar(self, *_):
        raise RuntimeError("database unavailable")

    def rollback(self):
        self.rollbacks += 1


def test_lease_renew_failure_rolls_back():
    db = FailingDB()
    with pytest.raises(RuntimeError):
        jobqueue.renew(db, 1, token="valid")
    assert db.rollbacks == 1


def test_lease_finish_failure_rolls_back():
    db = FailingDB()
    with pytest.raises(RuntimeError):
        jobqueue.finish(db, 1, token="valid")
    assert db.rollbacks == 1


@pytest.mark.parametrize("method,status", [("GET", 200), ("POST", True), ("POST", 700)])
def test_transactional_audit_rejects_invalid_contract(method, status):
    db = Mock()
    db.in_transaction.return_value = True
    with pytest.raises(ValueError):
        audit.append_in_business_transaction(
            db, actor_id=1, action="example", resource="/api/x", method=method, status_code=status
        )
    db.add.assert_not_called()


def test_old_pg_evidence_cannot_skip_a_core_table():
    evidence = {"format": pg.FORMAT, "database": "source", "tables": {"tenants": {"rows": 0, "sha256": "0" * 64}}}
    sealed = pg.seal(evidence, b"A" * 32)
    with pytest.raises(ValueError, match="Incomplete legacy"):
        pg.compare(sealed, "postgresql://unused/source", b"A" * 32)
