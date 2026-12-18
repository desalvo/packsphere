import threading
import pytest
from packsphere import queue_worker as w


class Session:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def factory():
    return Session()


def test_finalize_requires_confirmed_cas(monkeypatch):
    monkeypatch.setattr(w, "finish", lambda *a, **kw: False)
    assert not w.finalize_owned_job(factory, 7, "token", success=True)
    monkeypatch.setattr(w, "finish", lambda *a, **kw: True)
    assert w.finalize_owned_job(factory, 7, "token", success=True)


def test_guard_refuses_missing_lease(monkeypatch):
    lost = threading.Event()
    monkeypatch.setattr(w, "renew", lambda *a, **kw: False)
    with pytest.raises(RuntimeError, match="lease lost"):
        w.lease_publication_guard(factory, 4, "t", lost)
    assert lost.is_set()


def test_guard_refuses_heartbeat_loss(monkeypatch):
    lost = threading.Event()
    lost.set()
    monkeypatch.setattr(w, "renew", lambda *a, **kw: pytest.fail("renew after heartbeat loss"))
    with pytest.raises(RuntimeError, match="heartbeat lost"):
        w.lease_publication_guard(factory, 4, "t", lost)


def test_guard_marks_database_error(monkeypatch):
    lost = threading.Event()

    def error(*a, **kw):
        raise OSError("db down")

    monkeypatch.setattr(w, "renew", error)
    with pytest.raises(OSError):
        w.lease_publication_guard(factory, 4, "t", lost)
    assert lost.is_set()


def test_guard_accepts_live_lease(monkeypatch):
    monkeypatch.setattr(w, "renew", lambda *a, **kw: True)
    assert w.lease_publication_guard(factory, 4, "t", threading.Event())
