"""Adversarial regression for outbox integrity and bounded retry processing."""

import pytest
from sqlalchemy import select
from packsphere.db import OutboxEvent
from packsphere.outbox import dispatch_batch, _retry_delay
from test_outbox import factory


@pytest.mark.parametrize(
    "payload",
    [
        '{"event_key":"other","kind":"upload_bytes","quantity":12,"unit":"bytes"}',
        '{"event_key":"event-1","kind":"upload_bytes","quantity":true,"unit":"bytes"}',
        '{"event_key":"event-1","kind":"upload_bytes","quantity":12,"unit":"bytes","unexpected":0}',
        '{"event_key":"event-1","event_key":"event-1","kind":"upload_bytes","quantity":12,"unit":"bytes"}',
        "[1,2,3]",
    ],
)
def test_invalid_outbox_payload_fails_closed(factory, payload):
    with factory() as db:
        db.scalar(select(OutboxEvent)).payload = payload
        db.commit()
    with pytest.raises(ValueError):
        dispatch_batch(factory)
    with factory() as db:
        assert db.scalar(select(OutboxEvent)).delivered is False


def test_retry_delay_is_bounded_for_extreme_counts():
    assert _retry_delay(15, 1) == 15
    assert _retry_delay(15, 2) == 30
    assert _retry_delay(15, 10**9) == 86400
    with pytest.raises(ValueError):
        _retry_delay(15, 0)


def test_reject_boolean_dispatcher_settings(factory):
    with pytest.raises(ValueError):
        dispatch_batch(factory, limit=True)
    with pytest.raises(ValueError):
        dispatch_batch(factory, max_attempts=True)
