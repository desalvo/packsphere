import pytest
from sqlalchemy.engine import make_url
from packsphere.backup_restore import restore_postgres_to_empty_database
from packsphere.config import Settings


class StubConn:
    def __init__(self, count):
        self.count = count

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, query):
        class Result:
            def __init__(self, count):
                self.count = count

            def scalar_one(self):
                return self.count

        return Result(self.count)


class StubEngine:
    def __init__(self, count):
        self.count = count
        self.disposed = False

    def connect(self):
        return StubConn(self.count)

    def dispose(self):
        self.disposed = True


def test_reject_source_target_equal_before_touching_backup():
    settings = Settings(database_url="postgresql://svc:password@localhost:5432/pack", jwt_secret="q" * 48)
    with pytest.raises(ValueError, match="source database"):
        restore_postgres_to_empty_database(settings, None, 1, "postgresql://other:secret@localhost/pack")


def test_reject_nonempty_target_before_touching_backup(monkeypatch):
    settings = Settings(database_url="postgresql://svc:password@localhost/pack", jwt_secret="q" * 48)
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/pg_restore")
    engine = StubEngine(3)
    with pytest.raises(ValueError, match="not empty"):
        restore_postgres_to_empty_database(
            settings, None, 1, "postgresql://svc:password@localhost/recovery", engine_factory=lambda url: engine
        )
    assert engine.disposed


def test_reject_sqlite_target():
    settings = Settings(database_url="postgresql://svc:password@localhost/pack", jwt_secret="q" * 48)
    with pytest.raises(ValueError, match="PostgreSQL source"):
        restore_postgres_to_empty_database(settings, None, 1, "sqlite:///unsafe.db")
