"""Regression checks for the VM evidence gate. No guest or network required."""

import json
from pathlib import Path
import runpy
import shutil

import pytest

HERE = Path(__file__).resolve().parent
verify = runpy.run_path(str(HERE / "validate.py"))["verify"]


@pytest.fixture
def evidence(tmp_path):
    for name in ("crash.json", "fence.json"):
        shutil.copyfile(HERE / "results" / name, tmp_path / name)
    return tmp_path


def test_recorded_pair_passes(evidence):
    verify(evidence)


def test_missing_trial_cannot_pass(evidence):
    (evidence / "fence.json").unlink()
    with pytest.raises(FileNotFoundError):
        verify(evidence)


def test_reused_guest_across_trials_is_rejected(evidence):
    path = evidence / "fence.json"
    data = json.loads(path.read_text())
    data["guest_boot_ids"][0] = json.loads((evidence / "crash.json").read_text())["guest_boot_ids"][0]
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="four distinct boots"):
        verify(evidence)


@pytest.mark.parametrize(
    "trial, field, value, reason",
    [
        ("crash", "physical_fencing_tested", True, "scope"),
        ("fence", "physical_hosts", 2, "scope"),
        ("crash", "writer_exclusion.mode", "QMP quit", "power"),
        ("fence", "queue.live_lease_blocked_admission", "false", "concurrency"),
        ("fence", "loss_to_manual_promotion_seconds", float("inf"), "order"),
        ("crash", "replication", "local", "replication"),
        ("crash", "writer_exclusion.process_return_code", 0, "power"),
        ("fence", "writer_exclusion.exclusive_lock_released_after", False, "device and port"),
        ("crash", "writer_exclusion.B_counter_range", [1, 1], "writer counters"),
        ("fence", "loss_to_manual_promotion_seconds", 0, "order"),
        ("crash", "queue.jobs_preserved", 1, "jobs"),
        ("fence", "queue.replacement_lease_distinct", False, "lease"),
        ("crash", "queue.duplicate_finish_denied", False, "concurrency"),
        ("fence", "queue.stale_actions_denied", ["renew", "finish"], "stale access"),
        ("fence", "transient_partition.forwarded_frames", [0, 1], "isolation"),
        ("fence", "transient_partition.dropped_frames", [1, 0], "bidirectional drop"),
        ("fence", "writer_exclusion.last_A_counter", 1, "writer counter regressed"),
        ("fence", "sustained_partition.old_writer_progress", [1, 2], "writer counter regressed"),
        ("fence", "sustained_partition.lab_promotion_guard_denied", False, "isolation"),
        ("fence", "transient_partition.acks", 2, "repair"),
        ("fence", "sustained_partition.no_premature_ack", False, "acknowledgement"),
        ("fence", "sustained_partition.old_writer_progress", [2, 2], "independent raw writer"),
        ("fence", "sustained_partition.unconfirmed_marker_absent", False, "fenced transaction"),
    ],
)
def test_inconsistent_trial_is_rejected(evidence, trial, field, value, reason):
    path = evidence / f"{trial}.json"
    data = json.loads(path.read_text())
    obj = data
    *keys, leaf = field.split(".")
    for key in keys:
        obj = obj[key]
    obj[leaf] = value
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match=reason):
        verify(evidence)


def test_ci_requires_both_reports_from_this_run(evidence):
    with pytest.raises(ValueError, match="provenance"):
        verify(evidence, sha="123", run_id="78")
    for mode in ("fence", "crash"):
        path = evidence / (mode + ".json")
        data = json.loads(path.read_text())
        data.update(source_sha="123", run_id="78")
        path.write_text(json.dumps(data))
    verify(evidence, sha="123", run_id="78")
    for sha, run in (("456", "78"), ("123", "79")):
        with pytest.raises(ValueError, match="provenance"):
            verify(evidence, sha=sha, run_id=run)
