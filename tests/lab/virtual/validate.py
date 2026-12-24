"""Consistency checks for the two captured runs. This does not sign evidence."""

from pathlib import Path
import json
import argparse
import math
import os
import uuid


def check(ok, label):
    if not ok:
        raise ValueError(label)


def verify(directory, *, sha=None, run_id=None):
    seen = set()
    for mode in ("crash", "fence"):
        data = json.loads((directory / (mode + ".json")).read_text())
        if sha is not None or run_id is not None:
            check(sha and run_id and data.get("source_sha") == sha and data.get("run_id") == run_id, "provenance")
        check(data["result"] == "pass" and data["mode"] == mode, "run")
        check(data["physical_hosts"] == 1 and data["physical_fencing_tested"] is False, "scope")
        ids = data["guest_boot_ids"]
        check(len(ids) == 2, "two kernels")
        seen.update(uuid.UUID(name) for name in ids)
        check(data["before"]["jobs_replicated"] == 2 and data["replication"] == "remote_apply", "replication")
        writer = data["writer_exclusion"]
        check(writer["mode"] == ("SIGKILL owned guest" if mode == "crash" else "QMP quit"), "power")
        check(writer["process_return_code"] == (-9 if mode == "crash" else 0), "power")
        check(
            writer["guest_control_port_closed"] is True
            and writer["exclusive_lock_held_before"] is True
            and writer["exclusive_lock_released_after"] is True,
            "device and port",
        )
        low, high = writer["B_counter_range"]
        check(writer["last_A_counter"] > 0 and high > low > 0 and writer["quiet_seconds"] >= 1, "writer counters")
        duration = data["loss_to_manual_promotion_seconds"]
        check(math.isfinite(duration) and duration >= writer["quiet_seconds"], "order")
        q = data["queue"]
        check(q["jobs_preserved"] == q["jobs_completed"] == 2 and q["audit_events_verified"] == 6, "jobs")
        check(
            q["attempts"] == [2, 1] and q["replacement_lease_distinct"] is True and q["artificial_expiry"] is True,
            "lease",
        )
        check(
            q["live_lease_blocked_admission"] is True
            and q["duplicate_finish_denied"] is True
            and q["new_publication_guard_passed"] is True,
            "concurrency",
        )
        check(
            q["publication_performed"] is False
            and set(q["stale_actions_denied"]) == {"renew", "finish", "publication_guard"},
            "stale access",
        )
        if mode == "fence":
            one, two = data["transient_partition"], data["sustained_partition"]
            for part in (one, two):
                check(
                    part["both_kernels_and_databases_live"] is True and part["standby_read_only"] is True, "live guests"
                )
                check(part["no_premature_ack"] is True and part["wait_event"] == "SyncRep", "acknowledgement")
                check(part["lab_promotion_guard_denied"] is True and part["forwarded_frames"] == [0, 0], "isolation")
                check(len(part["dropped_frames"]) == 2 and min(part["dropped_frames"]) > 0, "bidirectional drop")
                start, end = part["old_writer_progress"]
                check(end > start > 0, "independent raw writer")
            check(one["visible_after_repair"] is True and one["acks"] == 1, "repair")
            check(
                two["client_outcome"] == "disconnected" and two["unconfirmed_marker_absent"] is True,
                "fenced transaction",
            )
    check(len(seen) == 4, "four distinct boots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--ci", action="store_true", help="Require fresh evidence from this commit and workflow run")
    args = parser.parse_args()
    if args.ci:
        verify(args.directory, sha=os.environ["GITHUB_SHA"], run_id=os.environ["GITHUB_RUN_ID"])
    else:
        verify(args.directory)
    print("Two isolated VM scenarios passed. Physical failure domains unverified.")
    for mode in ("fence", "crash"):
        data = json.loads((args.directory / (mode + ".json")).read_text())
        duration = data["loss_to_manual_promotion_seconds"]
        print(f"- {mode} completed 2/2 jobs once. Time to manual promotion was {duration:.3f} s.")
