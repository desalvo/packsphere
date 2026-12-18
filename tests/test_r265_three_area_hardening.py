import pytest
from packsphere import audit, jobqueue


def test_audit_malformed_ip_never_breaks_audit():
    assert audit.normalized_ip(["127.0.0.1"]) == ""
    assert audit.normalized_ip({"address": "127.0.0.1"}) == ""
    assert audit.normalized_ip("127.0.0.1") == "127.0.0.1"


def test_claim_database_failure_rolls_back_admission():
    class Dialect:
        name = "postgresql"

    class Bind:
        dialect = Dialect()

    class Session:
        bind = Bind()
        rolled_back = False

        def execute(self, *args):
            raise RuntimeError("advisory lock unavailable")

        def rollback(self):
            self.rolled_back = True

    db = Session()
    with pytest.raises(RuntimeError, match="advisory lock"):
        jobqueue.claim(db)
    assert db.rolled_back
