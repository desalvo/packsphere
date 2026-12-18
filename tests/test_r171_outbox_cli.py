import json
import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from packsphere.db import Base, User, Tenant, LedgerEvent, OutboxEvent
from packsphere.outbox import dispatch_batch
from packsphere.outbox_cli import list_dead_letters, run_cli


@pytest.fixture
def sf(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "outbox.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        db.add(User(id=1, username="user1", password_hash="x"))
        db.add(Tenant(id=1, slug="one", owner_id=1))
        db.add(Tenant(id=2, slug="two", owner_id=1))
        db.add_all(
            [
                LedgerEvent(tenant_id=i, event_key=f"event{i}", kind="upload_bytes", quantity=5, unit="bytes")
                for i in (1, 2)
            ]
        )
        db.add_all(
            [
                OutboxEvent(
                    tenant_id=i,
                    event_key=f"ledger:event{i}",
                    event_type="usage.recorded",
                    payload=json.dumps(
                        {"event_key": f"event{i}", "kind": "upload_bytes", "quantity": 5, "unit": "bytes"}
                    ),
                )
                for i in (1, 2)
            ]
        )
        db.commit()
    yield factory
    engine.dispose()


def test_dispatch_inspect_and_stats(sf, capsys):
    assert run_cli(["stats"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)["pending"] == 2
    assert run_cli(["dispatch", "--limit", "2"], factory=sf) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["delivered_in_run"] == 2 and result["delivered"] == 2
    assert run_cli(["dispatch"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)["delivered_in_run"] == 0


def test_dead_letter_tenant_isolation_and_requeue(sf, capsys):
    with sf() as db:
        for row in db.scalars(select(OutboxEvent)):
            row.dead_letter = True
        db.commit()
    assert [r["event_key"] for r in list_dead_letters(sf, 1)] == ["ledger:event1"]
    assert run_cli(["dead-letters", "--tenant", "2"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)[0]["event_key"] == "ledger:event2"
    assert run_cli(["requeue", "--tenant", "2", "--event-id", "1", "--confirm"], factory=sf) == 1
    assert not json.loads(capsys.readouterr().out)["requeued"]
    assert run_cli(["requeue", "--tenant", "1", "--event-id", "1", "--confirm"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)["requeued"]
    assert run_cli(["dispatch"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)["delivered_in_run"] == 1


def test_requeue_requires_confirmation(sf):
    with pytest.raises(SystemExit):
        run_cli(["requeue", "--tenant", "1", "--event-id", "1"], factory=sf)


def test_reject_invalid_arguments(sf):
    for args in (
        ["dead-letters", "--tenant", "0"],
        ["dead-letters", "--tenant", "1", "--limit", "0"],
        ["dispatch", "--limit", "0"],
        ["requeue", "--tenant", "1", "--event-id", "0", "--confirm"],
    ):
        with pytest.raises(SystemExit):
            run_cli(args, factory=sf)
