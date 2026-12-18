"""A recomputed transport digest must not authenticate semantically false prices."""

import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from packsphere.invoice_drafts import verify


def sample():
    d = {
        "document_type": "NON_FISCAL_PREVIEW",
        "billable": False,
        "tenant": "demo",
        "plan": "developer",
        "currency": "EUR",
        "period_start": "2026-01-01T00:00:00+00:00",
        "period_end": "2026-02-01T00:00:00+00:00",
        "lines": [
            {"metric": "upload_bytes", "quantity": 0, "unit": "bytes", "rate_eur": "0.01", "amount_eur": "0.000000"},
            {"metric": "download_bytes", "quantity": 0, "unit": "bytes", "rate_eur": "0.05", "amount_eur": "0.000000"},
            {
                "metric": "storage_byte_hours",
                "quantity": 0,
                "unit": "byte_hours",
                "rate_eur": "0.002",
                "amount_eur": "0.000000",
            },
            {"metric": "publish_jobs", "quantity": 2, "unit": "jobs", "rate_eur": "0.10", "amount_eur": "0.200000"},
        ],
        "subtotal_eur": "0.20",
        "tax_rate_percent": "22",
        "tax_eur": "0.04",
        "total_eur": "0.24",
        "disclaimer": "Not a tax invoice. No payment or fiscal obligation is created.",
    }
    return resign(d)


def resign(d):
    d.pop("sha256", None)
    d["sha256"] = hashlib.sha256(
        json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    return d


def test_valid_preview():
    assert verify(sample())


def test_rehashed_fraudulent_totals():
    for field, value in [
        ("subtotal_eur", "900.00"),
        ("tax_eur", "0.05"),
        ("total_eur", "999.99"),
        ("tax_rate_percent", "200"),
        ("currency", "USD"),
        ("plan", "team"),
    ]:
        d = deepcopy(sample())
        d[field] = value
        assert not verify(resign(d)), field


def test_rehashed_fraudulent_lines():
    for field, value in [
        ("quantity", 1000000),
        ("quantity", True),
        ("rate_eur", "1"),
        ("amount_eur", "0.3"),
        ("unit", "jobs"),
    ]:
        d = deepcopy(sample())
        d["lines"][0][field] = value
        assert not verify(resign(d)), field


def test_missing_duplicate_extra_lines_and_extra_fields():
    d = sample()
    d["lines"].pop()
    assert not verify(resign(d))
    d = sample()
    d["lines"].append(deepcopy(d["lines"][0]))
    assert not verify(resign(d))
    d = sample()
    d["evil"] = True
    assert not verify(resign(d))


def test_invalid_dates_and_digest():
    d = sample()
    d["period_end"] = d["period_start"]
    assert not verify(resign(d))
    d = sample()
    d["sha256"] = "x" * 64
    assert not verify(d)
