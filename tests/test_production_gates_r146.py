from datetime import datetime, timezone, timedelta
import copy
import json
from packsphere.production_gates import REQUIRED, evaluate, main

NOW = datetime(2026, 10, 15, tzinfo=timezone.utc)


def valid():
    row = {
        "passed": True,
        "verifier": "isolated-runner",
        "run_id": "fixture:42",
        "sha256": "a" * 64,
        "verified_at": NOW.isoformat(),
    }
    return {domain: {check: dict(row) for check in checks} for domain, checks in REQUIRED.items()}


def test_missing_everything_fails_closed():
    report = evaluate({}, now=NOW)
    assert not report["ready"]
    assert all(not d["ready"] for d in report["domains"].values())


def test_all_valid_accepts():
    assert evaluate(valid(), now=NOW)["ready"]


def test_each_domain_independently_rejected():
    for domain, checks in REQUIRED.items():
        data = valid()
        del data[domain][checks[0]]
        result = evaluate(data, now=NOW)
        assert not result["ready"]
        assert result["domains"][domain]["missing_or_invalid"] == [checks[0]]
        assert all(d["ready"] for key, d in result["domains"].items() if key != domain)


def test_stale_future_and_naive_timestamps_fail():
    for date in (NOW - timedelta(days=32), NOW + timedelta(minutes=1)):
        data = valid()
        data["disaster_recovery"]["s3_restore"]["verified_at"] = date.isoformat()
        assert not evaluate(data, now=NOW)["ready"]
    data = valid()
    data["repository_security"]["key_rotation"]["verified_at"] = "2026-10-15T00:00:00"
    assert not evaluate(data, now=NOW)["ready"]


def test_invalid_signature_metadata_fails():
    for field, value in [("sha256", "abc"), ("run_id", ""), ("verifier", ""), ("passed", 1)]:
        data = valid()
        data["ha_billing"]["payment_provider"][field] = value
        assert not evaluate(data, now=NOW)["ready"]


def test_deterministic_report():
    data = valid()
    assert evaluate(data, now=NOW)["assessment_sha256"] == evaluate(copy.deepcopy(data), now=NOW)["assessment_sha256"]


def test_cli_invalid_evidence(tmp_path, capsys):
    path = tmp_path / "evidence.json"
    path.write_text("{}")
    assert main([str(path)]) == 1
    assert json.loads(capsys.readouterr().out)["ready"] is False
    path.write_text("{broken")
    assert main([str(path)]) == 2
