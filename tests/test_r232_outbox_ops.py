import json
from sqlalchemy import select
from packsphere.db import OutboxEvent
from packsphere.outbox import outbox_stats, inspect_dead_letter
from packsphere.outbox_cli import run_cli
from test_r171_outbox_cli import sf


def test_tenant_statistics(sf, capsys):
    assert outbox_stats(sf, 1)["total"] == 1
    assert outbox_stats(sf, 2)["total"] == 1
    assert run_cli(["stats", "--tenant", "1"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)["pending"] == 1


def test_inspect_and_guarded_requeue(sf, capsys):
    with sf() as db:
        event = db.scalar(select(OutboxEvent).where(OutboxEvent.tenant_id == 1))
        event.dead_letter = True
        db.commit()
    assert run_cli(["inspect", "--tenant", "1", "--event-id", "1"], factory=sf) == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True
    with sf() as db:
        event = db.scalar(select(OutboxEvent).where(OutboxEvent.tenant_id == 1))
        event.payload = '{"event_key":"event1","kind":"upload_bytes","quantity":999,"unit":"bytes"}'
        db.commit()
    assert run_cli(["requeue", "--tenant", "1", "--event-id", "1", "--confirm", "--validate"], factory=sf) == 1
    assert json.loads(capsys.readouterr().out)["inspection"]["valid"] is False
    with sf() as db:
        assert db.scalar(select(OutboxEvent).where(OutboxEvent.tenant_id == 1)).dead_letter is True


def test_cross_tenant_inspection(sf):
    with sf() as db:
        for event in db.scalars(select(OutboxEvent)):
            event.dead_letter = True
        db.commit()
    with sf() as db:
        assert inspect_dead_letter(db, 2, 1)["found"] is False
        assert inspect_dead_letter(db, 2, 2)["valid"] is True
