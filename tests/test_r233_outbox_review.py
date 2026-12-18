import json
from sqlalchemy import select
from packsphere.db import OutboxEvent
from packsphere.outbox import review_dead_letters
from packsphere.outbox_cli import run_cli
from test_r171_outbox_cli import sf


def mark_dead(sf):
    with sf() as db:
        for row in db.scalars(select(OutboxEvent)):
            row.dead_letter = True
        db.commit()


def test_dry_run_is_read_only_and_tenant_scoped(sf, capsys):
    mark_dead(sf)
    assert run_cli(["review", "--tenant", "1"], factory=sf) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["reviewed"] == 1 and report["requeued"] == 0
    with sf() as db:
        assert len(db.scalars(select(OutboxEvent).where(OutboxEvent.dead_letter.is_(True))).all()) == 2


def test_confirm_requeues_only_selected_tenant(sf, capsys):
    mark_dead(sf)
    assert run_cli(["review", "--tenant", "1", "--confirm"], factory=sf) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["requeued"] == 1
    with sf() as db:
        rows = db.scalars(select(OutboxEvent).order_by(OutboxEvent.tenant_id)).all()
        assert not rows[0].dead_letter and rows[1].dead_letter


def test_invalid_event_blocks_batch_atomically(sf):
    mark_dead(sf)
    with sf() as db:
        row = db.scalar(select(OutboxEvent).where(OutboxEvent.tenant_id == 1))
        row.payload = '{"invalid":true}'
        db.commit()
    with sf() as db:
        result = review_dead_letters(db, 1, apply=True)
        assert not result["valid"] and result["requeued"] == 0
    with sf() as db:
        assert db.scalar(select(OutboxEvent).where(OutboxEvent.tenant_id == 1)).dead_letter


def test_review_bounds(sf):
    import pytest

    with sf() as db:
        for limit in (0, 101, True):
            with pytest.raises(ValueError):
                review_dead_letters(db, 1, limit=limit)
