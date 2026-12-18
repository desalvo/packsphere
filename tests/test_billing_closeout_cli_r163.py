import json
import pytest
from packsphere import billing_closeout_cli as cli
from packsphere.billing_receipts import digest


def payload():
    obj = {
        "schema": "packsphere.billing.closeout.v1",
        "tenant_id": 7,
        "through_id": 0,
        "count": 0,
        "currency": "EUR",
        "summary": {
            "expected_minor": 0,
            "recorded_minor": 0,
            "remaining_minor": 0,
            "excess_minor": 0,
            "requires_review": 0,
            "statuses": {},
        },
        "items": [],
        "fiscal_invoice": False,
        "verified_payment": False,
        "notice": "Administrative reconciliation only; external payments and fiscal issuance are unverified.",
    }
    obj["sha256"] = digest(obj)
    return obj


class FakeDb:
    def __init__(self):
        self.calls = []

    def execute(self, statement):
        self.calls.append(str(statement))


def test_export_snapshot_and_verify(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "closeout", lambda db, tenant: payload())
    db = FakeDb()
    out = tmp_path / "closeout.json"
    answer = cli.export_closeout(db, 7, out)
    assert answer["count"] == 0 and out.stat().st_mode & 0o777 == 0o600
    assert db.calls == ["SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"]
    assert cli.verify_file(out)["verified"] is True
    with pytest.raises(ValueError):
        cli.export_closeout(db, 7, out)


def test_reject_non_postgres(tmp_path):
    with pytest.raises(ValueError, match="PostgreSQL"):
        cli.export_closeout(FakeDb(), 7, tmp_path / "out", engine_dialect="sqlite")


def test_tampered_file(tmp_path):
    out = tmp_path / "a.json"
    p = payload()
    p["count"] = 3
    out.write_text(json.dumps(p))
    with pytest.raises(ValueError):
        cli.verify_file(out)


def test_symlink_rejected(tmp_path):
    out = tmp_path / "file"
    out.write_text(json.dumps(payload()))
    link = tmp_path / "link"
    link.symlink_to(out)
    with pytest.raises(OSError):
        cli.verify_file(link)


def test_export_rejects_symlink_parent(tmp_path, monkeypatch):
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    monkeypatch.setattr(cli, "closeout", lambda *_: payload())
    with pytest.raises(ValueError):
        cli.export_closeout(FakeDb(), 7, tmp_path / "link" / "closeout.json")
