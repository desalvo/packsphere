import threading
from types import SimpleNamespace
from packsphere import queue_worker as w


def test_terminal_report_requires_database_confirmation(monkeypatch, tmp_path):
    reports = []
    monkeypatch.setattr(w, "write_report", lambda *args: reports.append(args[-1]))
    for finalized, healthy, expected in [
        (False, False, "uncertain"),
        (False, True, "uncertain"),
        (True, True, "completed"),
        (True, False, "failed"),
    ]:
        w.publish_terminal_report(
            str(tmp_path), 1, kind="mirror", success=True, finalized=finalized, heartbeat_lost=not healthy
        )
        assert reports[-1]["status"] == expected


def test_database_error_never_produces_success(monkeypatch, tmp_path):
    job = SimpleNamespace(id=2, kind="oci_replica", lease_token="token")
    reports = []
    monkeypatch.setattr(w, "write_report", lambda *a: reports.append(a[-1]))

    def fail(*a, **kw):
        raise ConnectionError("db offline")

    monkeypatch.setattr(w, "finalize_owned_job", fail)
    assert not w.complete_and_report(None, str(tmp_path), job, success=True)
    assert reports[-1]["status"] == "uncertain"


def test_rejected_lease_never_produces_success(monkeypatch, tmp_path):
    job = SimpleNamespace(id=3, kind="mirror", lease_token="token")
    reports = []
    monkeypatch.setattr(w, "write_report", lambda *a: reports.append(a[-1]))
    monkeypatch.setattr(w, "finalize_owned_job", lambda *a, **kw: False)
    assert not w.complete_and_report(None, str(tmp_path), job, success=True)
    assert reports[-1]["status"] == "uncertain"


def test_healthy_confirmed_completion(monkeypatch, tmp_path):
    job = SimpleNamespace(id=3, kind="mirror", lease_token="token")
    reports = []
    monkeypatch.setattr(w, "write_report", lambda *a: reports.append(a[-1]))
    monkeypatch.setattr(w, "finalize_owned_job", lambda *a, **kw: True)
    assert w.complete_and_report(None, str(tmp_path), job, success=True)
    assert reports[-1]["status"] == "completed"


def test_heartbeat_does_not_stop_fails_closed():
    class Stuck:
        def join(self, timeout):
            assert timeout == 5

        def is_alive(self):
            return True

    stop = threading.Event()
    lost = threading.Event()
    assert not w.stop_job_heartbeat(stop, Stuck(), lost)
    assert stop.is_set() and lost.is_set()


def test_non_publication_job_does_not_emit_report(monkeypatch, tmp_path):
    monkeypatch.setattr(w, "write_report", lambda *a: 1 / 0)
    assert not w.publish_terminal_report(str(tmp_path), 1, kind="backup", success=True, finalized=True)
