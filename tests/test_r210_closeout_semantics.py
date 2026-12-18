"""Offline billing closeout verification must reject re-hashed inconsistent reports."""

import copy
import json
import os
import pytest
from packsphere.billing_closeout import verify_closeout
from packsphere.billing_closeout_cli import verify_file
from packsphere.billing_receipts import digest


def sample():
    item = {
        "schema": "packsphere.billing.settlement.v1",
        "tenant_id": 1,
        "draft_id": 2,
        "currency": "EUR",
        "expected_minor": 200,
        "recorded_minor": 50,
        "remaining_minor": 150,
        "excess_minor": 0,
        "administrative_status": "partially_recorded",
        "verified_payment": False,
        "fiscal_invoice": False,
    }
    item["sha256"] = digest(item)
    obj = {
        "schema": "packsphere.billing.closeout.v1",
        "tenant_id": 1,
        "through_id": 2,
        "count": 1,
        "currency": "EUR",
        "summary": {
            "expected_minor": 200,
            "recorded_minor": 50,
            "remaining_minor": 150,
            "excess_minor": 0,
            "requires_review": 0,
            "statuses": {"partially_recorded": 1},
        },
        "items": [item],
        "fiscal_invoice": False,
        "verified_payment": False,
        "notice": "Non-fiscal",
    }
    obj["sha256"] = digest(obj)
    return obj


def resign(p):
    p["sha256"] = digest({k: v for k, v in p.items() if k != "sha256"})
    return p


def test_valid_report():
    assert verify_closeout(sample())


@pytest.mark.parametrize(
    "mutator",
    [
        lambda p: p["summary"].__setitem__("recorded_minor", 300),
        lambda p: p["summary"]["statuses"].__setitem__("partially_recorded", 2),
        lambda p: p["items"][0].__setitem__("remaining_minor", 140),
        lambda p: p.__setitem__("through_id", 1),
        lambda p: p.__setitem__("fiscal_invoice", True),
        lambda p: p.__setitem__("count", True),
        lambda p: p.__setitem__("unexpected", "value"),
    ],
)
def test_rehashed_inconsistent_reports_rejected(mutator):
    payload = sample()
    mutator(payload)
    if "sha256" in payload["items"][0]:
        item = payload["items"][0]
        item["sha256"] = digest({k: v for k, v in item.items() if k != "sha256"})
    resign(payload)
    with pytest.raises(ValueError):
        verify_closeout(payload)


def test_hardlink_export_rejected(tmp_path):
    source = tmp_path / "report.json"
    source.write_text(json.dumps(sample()))
    alias = tmp_path / "alias.json"
    os.link(source, alias)
    with pytest.raises(ValueError, match="Unsafe"):
        verify_file(alias)
