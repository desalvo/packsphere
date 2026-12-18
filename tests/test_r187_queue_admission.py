import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from packsphere.db import Base, ServerOption
from packsphere.jobqueue import enqueue, claim, configured_concurrency, validate_concurrency


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'admission.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.mark.parametrize("value", [0, -1, 129, True, False, 2.5, "2", None])
def test_bad_default_concurrency_rejected_before_lock(db, value):
    enqueue(db, "backup", {})
    with pytest.raises(ValueError):
        claim(db, default_concurrency=value)
    assert not db.in_transaction()


@pytest.mark.parametrize("value", [0, -1, 129, 1.5])
def test_invalid_server_option_rolls_back(db, value):
    enqueue(db, "backup", {})
    db.add(ServerOption(key="max_concurrent_jobs", value=value))
    db.commit()
    with pytest.raises(ValueError):
        claim(db)
    assert not db.in_transaction()


def test_admission_limit_one(db):
    enqueue(db, "backup", {})
    enqueue(db, "backup", {})
    db.add(ServerOption(key="max_concurrent_jobs", value=1))
    db.commit()
    assert claim(db) is not None
    assert claim(db) is None
    assert not db.in_transaction()


def test_valid_server_setting():
    assert validate_concurrency(128) == 128
    assert configured_concurrency(None, 4) == 4
