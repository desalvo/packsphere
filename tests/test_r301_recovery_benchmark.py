"""Exercise real offline staging and adversarial authenticated timing reports."""

import copy
import json
import os
from unittest.mock import patch

import pytest

from packsphere import recovery_benchmark as benchmark, recovery_set
from test_recovery_set_r95 import setup


@pytest.fixture
def key(tmp_path):
    path = tmp_path / "key"
    path.write_bytes(b"k" * 32)
    path.chmod(0o600)
    return path


def result():
    return {
        "rehearsal_verified": True,
        "bundle_sha256": "a" * 64,
        "staged_files": 3,
        "s3_inventory_objects": 1,
        **{
            name: False
            for name in (
                "services_activated",
                "secrets_activated",
                "s3_restored",
                "postgres_imported",
                "ready_for_manual_activation",
            )
        },
    }


def make_report(tmp_path, key, *, name="report", elapsed=2, budget=3):
    path = tmp_path / name
    with (
        patch.object(benchmark.recovery_drill, "rehearse", return_value=result()),
        patch.object(benchmark.time, "monotonic", side_effect=[100, 100 + elapsed]),
    ):
        row = benchmark.run("a", "b", "s3", tmp_path / "stage", path, budget_seconds=budget, hmac_key_file=key)
    return path, row


def test_real_signed_rehearsal_and_history(tmp_path, key, capsys):
    bundle, export, _ = setup(tmp_path)
    attestation = tmp_path / "attestation.json"
    recovery_set.create(bundle, export, attestation, writers_stopped=True, hmac_key_file=key)
    report = tmp_path / "report.json"
    row = benchmark.run(
        attestation, bundle, export, tmp_path / "restored", report, budget_seconds=30, hmac_key_file=key
    )
    assert row["within_budget"]
    assert benchmark.verify(report, hmac_key_file=key) == row
    assert benchmark.history([report], hmac_key_file=key)["runs"] == 1
    assert (tmp_path / "restored/artifacts/test").read_text() == "hello"
    assert report.stat().st_mode & 0o777 == 0o600
    assert b"k" * 32 not in report.read_bytes()
    assert row["services_activated"] is False
    assert (
        benchmark.main(
            [
                "run",
                str(attestation),
                str(bundle),
                str(export),
                str(tmp_path / "cli-stage"),
                str(tmp_path / "cli-report"),
                "--budget-seconds",
                "30",
                "--hmac-key-file",
                str(key),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["within_budget"] is True
    assert benchmark.history([report, tmp_path / "cli-report"], hmac_key_file=key)["runs"] == 2


def test_monotonic_budget_and_cli_exit(tmp_path, key, capsys):
    path, row = make_report(tmp_path, key, elapsed=4, budget=3)
    assert row["elapsed_seconds"] == 4
    assert row["within_budget"] is False
    assert benchmark.main(["verify", str(path), "--hmac-key-file", str(key)]) == 1
    assert json.loads(capsys.readouterr().out)["within_budget"] is False
    assert benchmark.main(["history", str(path), "--hmac-key-file", str(key)]) == 1
    assert json.loads(capsys.readouterr().out)["over_budget_runs"] == 1


@pytest.mark.parametrize("budget", [0, -1, True, float("nan"), float("inf"), 10**1000])
def test_invalid_budget_before_staging(tmp_path, key, budget):
    with patch.object(benchmark.recovery_drill, "rehearse") as stage:
        with pytest.raises(ValueError, match="budget"):
            benchmark.run(
                "a", "b", "s3", tmp_path / "stage", tmp_path / "report", budget_seconds=budget, hmac_key_file=key
            )
        stage.assert_not_called()


def test_no_overwrite_before_staging(tmp_path, key):
    path, _ = make_report(tmp_path, key)
    before = path.read_bytes()
    with patch.object(benchmark.recovery_drill, "rehearse") as stage:
        with pytest.raises(FileExistsError):
            benchmark.run("a", "b", "s3", tmp_path / "stage", path, budget_seconds=3, hmac_key_file=key)
        stage.assert_not_called()
    assert path.read_bytes() == before


def test_wrong_key_and_modified_payload_rejected(tmp_path, key):
    path, _ = make_report(tmp_path, key)
    key.write_bytes(b"x" * 32)
    with pytest.raises(ValueError, match="authentication"):
        benchmark.verify(path, hmac_key_file=key)
    key.write_bytes(b"k" * 32)
    packet = json.loads(path.read_text())
    packet["payload"]["elapsed_seconds"] = 1
    path.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="authentication"):
        benchmark.verify(path, hmac_key_file=key)


@pytest.mark.parametrize(
    "change",
    [
        {"within_budget": 1},
        {"staged_files": True},
        {"services_activated": True},
        {"elapsed_seconds": -1},
        {"budget_seconds": 0},
        {"bundle_sha256": "bad"},
        {"started_at": "2026-01-01T12:00:00"},
        {"scope": "production certified"},
    ],
)
def test_signed_but_invalid_claims_rejected(tmp_path, key, change):
    path, row = make_report(tmp_path, key)
    row.update(change)
    # Recompute an otherwise valid envelope to exercise schema, not only HMAC.
    import hashlib
    import hmac

    packet = {"payload": row, "hmac_sha256": hmac.new(b"k" * 32, benchmark._canonical(row), hashlib.sha256).hexdigest()}
    path.write_bytes(benchmark._canonical(packet))
    with pytest.raises(ValueError):
        benchmark.verify(path, hmac_key_file=key)


def test_unsafe_inputs_and_private_key(tmp_path, key):
    path, _ = make_report(tmp_path, key)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(OSError):
        benchmark.verify(link, hmac_key_file=key)
    os.link(path, tmp_path / "hardlink")
    with pytest.raises(ValueError, match="Unsafe"):
        benchmark.verify(path, hmac_key_file=key)
    key.chmod(0o644)
    with patch.object(benchmark.recovery_drill, "rehearse") as stage:
        with pytest.raises(ValueError, match="Unsafe"):
            benchmark.run("a", "b", "s3", "stage", tmp_path / "new", budget_seconds=3, hmac_key_file=key)
        stage.assert_not_called()


def test_history_order_deduplication_and_bundle_boundary(tmp_path, key):
    first, a = make_report(tmp_path, key, name="first", elapsed=2)
    second, b = make_report(tmp_path, key, name="second", elapsed=6)
    report = benchmark.history([second, first], hmac_key_file=key, expected_bundle_sha256="a" * 64)
    assert report["runs"] == 2
    assert report["median_seconds"] == 4
    assert report["worst_seconds"] == 6
    assert report["latest"]["run_id"] == b["run_id"]
    with pytest.raises(ValueError, match="Duplicate"):
        benchmark.history([first, first], hmac_key_file=key)
    with pytest.raises(ValueError, match="different source"):
        benchmark.history([first], hmac_key_file=key, expected_bundle_sha256="b" * 64)
    changed = copy.deepcopy(b)
    changed["bundle_sha256"] = "b" * 64
    second.write_bytes(benchmark._canonical(benchmark._seal(changed, b"k" * 32)))
    with pytest.raises(ValueError, match="different source"):
        benchmark.history([first, second], hmac_key_file=key)


def test_failed_rehearsal_never_creates_success_report(tmp_path, key):
    with patch.object(benchmark.recovery_drill, "rehearse", side_effect=ValueError("corrupt source")):
        with pytest.raises(ValueError, match="corrupt source"):
            benchmark.run("a", "b", "s3", tmp_path / "stage", tmp_path / "report", budget_seconds=3, hmac_key_file=key)
    assert not (tmp_path / "report").exists()


def test_link_publication_failure_cleans_temporary_file(tmp_path, key):
    with patch.object(benchmark.os, "link", side_effect=OSError("injected publication failure")):
        with pytest.raises(OSError):
            make_report(tmp_path, key)
    assert not (tmp_path / "report").exists()
    assert not list(tmp_path.glob(".benchmark-*.tmp"))


def test_cli_fails_without_exposing_sensitive_paths(tmp_path, key, capsys):
    assert benchmark.main(["verify", "/secret/private/path", "--hmac-key-file", str(key)]) == 2
    text = capsys.readouterr().out
    assert "/secret" not in text
    assert json.loads(text)["verified"] is False


@pytest.mark.parametrize("raw", [b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1,"x":2}', b"{}"])
def test_malformed_json_reports(tmp_path, key, raw):
    path = tmp_path / "bad"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        benchmark.verify(path, hmac_key_file=key)


def test_history_limits_and_empty_selection(tmp_path, key):
    path, _ = make_report(tmp_path, key)
    with pytest.raises(ValueError, match="empty"):
        benchmark.history([], hmac_key_file=key)
    with patch.object(benchmark, "MAX_HISTORY", 1):
        with pytest.raises(ValueError, match="limit"):
            benchmark.history([path, path], hmac_key_file=key)


def test_key_change_during_rehearsal_does_not_publish(tmp_path, key):
    def changed(*args, **kwargs):
        key.write_bytes(b"x" * 32)
        return result()

    with patch.object(benchmark.recovery_drill, "rehearse", side_effect=changed):
        with pytest.raises(ValueError, match="key changed"):
            benchmark.run("a", "b", "s3", "stage", tmp_path / "report", budget_seconds=3, hmac_key_file=key)
    assert not (tmp_path / "report").exists()


def test_publication_race_never_replaces_existing_file(tmp_path, key):
    actual_link = os.link

    def raced(source, target, **kwargs):
        (tmp_path / "report").write_bytes(b"other writer")
        return actual_link(source, target, **kwargs)

    with patch.object(benchmark.os, "link", side_effect=raced):
        with pytest.raises(FileExistsError):
            make_report(tmp_path, key)
    assert (tmp_path / "report").read_bytes() == b"other writer"
    assert not list(tmp_path.glob(".benchmark-*.tmp"))
