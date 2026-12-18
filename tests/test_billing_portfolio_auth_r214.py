import copy
import json
import os
import pytest
from packsphere.billing_portfolio import authenticate_portfolio_evidence, verify_portfolio_evidence
from packsphere.billing_receipts import digest
from packsphere.billing_portfolio_cli import verify_file, export_file

KEY = b"a" * 32


def evidence():
    page = {
        "schema": "packsphere.billing.portfolio.v1",
        "tenant_id": 7,
        "after_id": 0,
        "through_id": 0,
        "count": 0,
        "next_after_id": None,
        "currency": "EUR",
        "summary": dict.fromkeys(
            ("expected_minor", "recorded_minor", "remaining_minor", "excess_minor", "requires_review"), 0
        ),
        "items": [],
        "verified_payment": False,
        "fiscal_invoice": False,
        "notice": "Operator evidence only; bank settlement is not verified.",
    }
    page["sha256"] = digest(page)
    doc = {
        "schema": "packsphere.billing.portfolio.snapshot.v1",
        "tenant_id": 7,
        "through_id": 0,
        "count": 0,
        "summary": dict(page["summary"]),
        "pages": [{"after_id": 0, "count": 0, "sha256": page["sha256"]}],
        "evidence_pages": [page],
        "currency": "EUR",
        "verified_payment": False,
        "fiscal_invoice": False,
        "notice": "Administrative evidence only; external payments are not verified.",
    }
    doc["sha256"] = digest(doc)
    return doc


def test_signed_roundtrip_and_legacy():
    unsigned = evidence()
    assert verify_portfolio_evidence(unsigned)["valid"]
    with pytest.raises(ValueError):
        verify_portfolio_evidence(unsigned, require_authentication=True)
    signed = authenticate_portfolio_evidence(unsigned, KEY)
    assert verify_portfolio_evidence(signed, hmac_key=KEY, require_authentication=True)["valid"]
    assert unsigned.get("authentication") is None
    with pytest.raises(ValueError):
        verify_portfolio_evidence(signed)
    with pytest.raises(ValueError):
        verify_portfolio_evidence(signed, hmac_key=b"b" * 32)


def test_authentication_rejects_rehashed_tampering():
    report = authenticate_portfolio_evidence(evidence(), KEY)
    report["tenant_id"] = 8
    report["sha256"] = digest({k: v for k, v in report.items() if k not in ("sha256", "authentication")})
    with pytest.raises(ValueError):
        verify_portfolio_evidence(report, hmac_key=KEY)


def test_safe_offline_file(tmp_path):
    path = tmp_path / "report.json"
    path.write_text(json.dumps(authenticate_portfolio_evidence(evidence(), KEY)))
    assert verify_file(path, hmac_key=KEY, require_authentication=True)["valid"]
    link = tmp_path / "alias"
    link.symlink_to(path)
    with pytest.raises(OSError):
        verify_file(link, hmac_key=KEY)
    hardlink = tmp_path / "hardlink"
    os.link(path, hardlink)
    with pytest.raises(ValueError):
        verify_file(path, hmac_key=KEY)


def test_export_rejects_non_postgresql(tmp_path):
    with pytest.raises(ValueError, match="PostgreSQL"):
        export_file(None, 7, tmp_path / "out", engine_dialect="sqlite")
