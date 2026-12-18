from contextlib import contextmanager
from pathlib import Path
import pytest
from packsphere.mirror import run_mirror
from packsphere.publication_barrier import mirror_publication_barrier, PublicationLeaseLost


def test_requires_postgres(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=create_engine("sqlite:///:memory:"))
    with pytest.raises(PublicationLeaseLost):
        with mirror_publication_barrier(factory, 1, "some-token"):
            pass


def test_barrier_is_invoked_on_publish(tmp_path, monkeypatch):
    import packsphere.mirror as mirror

    monkeypatch.setattr(
        mirror, "_download_http", lambda entry, stage, budget, **kw: (stage / "a").write_bytes(b"data") or 4
    )
    counts = []

    @contextmanager
    def barrier():
        counts.append("enter")
        yield
        counts.append("exit")

    entry = {"name": "test", "protocol": "https", "url": "https://example.org/", "retain_snapshots": 2}
    run_mirror(entry, tmp_path, publication_barrier=barrier)
    assert counts == ["enter", "exit"]
    assert (tmp_path / "test" / "CURRENT").exists()


def test_barrier_failure_preserves_previous_pointer(tmp_path, monkeypatch):
    import packsphere.mirror as mirror

    monkeypatch.setattr(
        mirror, "_download_http", lambda entry, stage, budget, **kw: (stage / "a").write_bytes(b"data") or 4
    )
    entry = {"name": "test", "protocol": "https", "url": "https://example.org/", "retain_snapshots": 2}
    run_mirror(entry, tmp_path)
    previous = (tmp_path / "test" / "CURRENT").read_bytes()

    @contextmanager
    def barrier():
        raise PublicationLeaseLost("expired")
        yield

    with pytest.raises(PublicationLeaseLost):
        run_mirror(entry, tmp_path, publication_barrier=barrier)
    assert (tmp_path / "test" / "CURRENT").read_bytes() == previous


def test_barrier_fails_closed_if_lease_expires_during_publication(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    import packsphere.publication_barrier as module

    token = "valid-token"
    job = SimpleNamespace(
        status="running", lease_token=token, lease_until=datetime.now(timezone.utc) + timedelta(minutes=2)
    )
    calls = []

    class Session:
        bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def scalar(self, query):
            return job

        def execute(self, statement):
            calls.append("ping")

        def refresh(self, item):
            calls.append("refresh")

        def commit(self):
            calls.append("commit")

        def rollback(self):
            calls.append("rollback")

    with pytest.raises(PublicationLeaseLost):
        with module.mirror_publication_barrier(Session, 11, token):
            job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert calls == ["ping", "ping", "refresh", "rollback"]


def test_barrier_fails_closed_if_post_publish_database_ping_fails():
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace

    job = SimpleNamespace(
        status="running", lease_token="token", lease_until=datetime.now(timezone.utc) + timedelta(minutes=2)
    )
    calls = []

    class Session:
        bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def scalar(self, query):
            return job

        def execute(self, statement):
            calls.append("ping")
            if calls.count("ping") == 2:
                raise ConnectionError("connection lost")

        def refresh(self, item):
            calls.append("refresh")

        def commit(self):
            calls.append("commit")

        def rollback(self):
            calls.append("rollback")

    with pytest.raises(ConnectionError):
        with mirror_publication_barrier(Session, 11, "token"):
            pass
    assert calls == ["ping", "ping", "rollback"]


def test_post_swap_barrier_exception_retains_published_snapshot(tmp_path, monkeypatch):
    import packsphere.mirror as mirror

    monkeypatch.setattr(
        mirror, "_download_http", lambda entry, stage, budget, **kw: (stage / "a").write_bytes(b"data") or 4
    )
    entry = {"name": "test", "protocol": "https", "url": "https://example.org/", "retain_snapshots": 3}

    @contextmanager
    def post_swap_failure():
        yield
        raise PublicationLeaseLost("lease lost after swap")

    with pytest.raises(PublicationLeaseLost):
        run_mirror(entry, tmp_path, publication_barrier=post_swap_failure)
    current = (tmp_path / "test" / "CURRENT").read_text().strip()
    assert (tmp_path / "test" / current / "a").read_bytes() == b"data"
