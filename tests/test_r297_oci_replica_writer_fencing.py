"""Remote OCI replica writes must participate in cooperative DR fencing."""

from contextlib import contextmanager
from unittest.mock import patch
import pytest

from packsphere import oci_replica
from packsphere.writer_fencing import WriterFenceBusy


def test_partial_fencing_rejected_before_staging(tmp_path):
    with pytest.raises(oci_replica.ReplicaError, match="both engine and resource"):
        oci_replica.replicate(tmp_path, "example", fencing_engine=object())
    with pytest.raises(oci_replica.ReplicaError, match="both engine and resource"):
        oci_replica.replicate(tmp_path, "example", fencing_resource="capture")
    assert not (tmp_path / "oci-replica-staging").exists()


def test_capture_conflict_rejects_before_remote_or_local_mutation(tmp_path):
    @contextmanager
    def blocked(*args):
        raise WriterFenceBusy("capture active")
        yield

    with patch("packsphere.writer_fencing.coordinated_writer_lock", blocked):
        with pytest.raises(WriterFenceBusy, match="capture active"):
            oci_replica.replicate(tmp_path, "example", fencing_engine="pg", fencing_resource="capture")
    assert not (tmp_path / "oci-replica-staging").exists()


def test_fence_held_during_replica_and_both_publication_guards(tmp_path):
    held = []
    checks = []
    guard_calls = []

    @contextmanager
    def fence(engine, resource):
        assert (engine, resource) == ("pg", "capture")
        held.append(True)

        def check():
            assert held
            checks.append(True)

        try:
            yield check
        finally:
            held.pop()

    def fake_replica(*args, **kwargs):
        assert held
        guard = kwargs["publication_guard"]
        guard()
        guard()
        return {"name": "example", "dry_run": False}

    with (
        patch("packsphere.writer_fencing.coordinated_writer_lock", fence),
        patch.object(oci_replica, "_replicate_unfenced", side_effect=fake_replica),
    ):
        result = oci_replica.replicate(
            tmp_path,
            "example",
            fencing_engine="pg",
            fencing_resource="capture",
            publication_guard=lambda: guard_calls.append(True),
        )
    assert result["name"] == "example"
    assert len(guard_calls) == 2
    assert len(checks) == 6  # entry + 2 per guard + exit
    assert not held


def test_publication_guard_failure_does_not_release_fence_early(tmp_path):
    held = []

    @contextmanager
    def fence(*args):
        held.append(True)
        try:
            yield lambda: None
        finally:
            held.pop()

    def fake_replica(*args, **kwargs):
        kwargs["publication_guard"]()
        pytest.fail("publication proceeded despite failed lease")

    def lost_lease():
        assert held
        raise RuntimeError("lease lost")

    with (
        patch("packsphere.writer_fencing.coordinated_writer_lock", fence),
        patch.object(oci_replica, "_replicate_unfenced", side_effect=fake_replica),
    ):
        with pytest.raises(RuntimeError, match="lease lost"):
            oci_replica.replicate(
                tmp_path, "example", fencing_engine="pg", fencing_resource="capture", publication_guard=lost_lease
            )
    assert not held


def test_dry_run_preserves_validation_without_lock(tmp_path):
    with (
        patch.object(oci_replica, "_replicate_unfenced", return_value={"dry_run": True}) as run,
        patch("packsphere.writer_fencing.coordinated_writer_lock") as lock,
    ):
        assert oci_replica.replicate(
            tmp_path, "example", dry_run=True, fencing_engine="pg", fencing_resource="capture"
        )["dry_run"]
    lock.assert_not_called()
    run.assert_called_once()
