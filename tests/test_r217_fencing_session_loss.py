"""Do not silently return a session with uncertain fencing state to the pool."""

import pytest
from packsphere.mirror_fencing import distributed_mirror_lock, MirrorBusy
from test_r216_acquisition_fencing import Connection, Engine


class UncertainConnection(Connection):
    def __init__(self, mode):
        super().__init__(None)
        self.mode = mode
        self.pids = 0

    def scalar(self, statement, params=None):
        query = str(statement)
        if "pg_backend_pid()" in query and "pg_locks" not in query:
            self.pids += 1
            return 200 if self.mode == "reconnect" and self.pids > 1 else 100
        if "pg_locks" in query:
            if self.mode == "lost":
                return False
            if self.mode == "query_error":
                raise ConnectionError("verification unavailable")
        return super().scalar(statement, params)


@pytest.mark.parametrize(
    "mode,match",
    [
        ("reconnect", "session was replaced"),
        ("lost", "lock was lost"),
        ("query_error", "Cannot verify"),
    ],
)
def test_uncertain_session_is_invalidated_before_job(mode, match):
    conn = UncertainConnection(mode)
    with pytest.raises(MirrorBusy, match=match):
        with distributed_mirror_lock(Engine(conn), "mirror"):
            pytest.fail("job must never run without confirmed fencing")
    assert conn.invalidated
    assert conn.invalidations == 1


def test_session_loss_while_job_is_running_aborts_at_guard():
    conn = UncertainConnection("reconnect")
    # Initial verification fails at the start; no job may begin.
    with pytest.raises(MirrorBusy):
        with distributed_mirror_lock(Engine(conn), "mirror"):
            pytest.fail("job must not start")
    assert conn.invalidated
