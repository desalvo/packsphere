"""Standalone global queue worker; start multiple replicas for bounded concurrency."""

import argparse
from contextlib import nullcontext
import os
import logging
import threading
import signal
import time
from .config import Settings
from .db import make_engine, session_factory
from .jobqueue import claim, finish, renew
from .backups import create_backup
from .mirror import load_config, run_mirror
from .mirror_fencing import distributed_mirror_lock
from .publication_barrier import mirror_publication_barrier
from .oci_replica import replicate
from .oci_replica_scheduler import enqueue_due
from pathlib import Path
import json
from datetime import datetime, timezone
from .mirror_job_reports import write_report, prune_reports


def install_shutdown_handlers(stop_event, *, register=signal.signal):
    """Drain on TERM/INT: finish an already claimed job, claim no new ones."""

    def handle_shutdown(_signum, _frame):
        stop_event.set()

    register(signal.SIGTERM, handle_shutdown)
    register(signal.SIGINT, handle_shutdown)


def should_continue(*, shutdown_event, once=False):
    return not once and not shutdown_event.is_set()


def finalize_owned_job(factory, job_id, token, *, success, error=None):
    """Confirm terminal state with a CAS-style lease check, never infer success."""
    with factory() as session:
        return bool(finish(session, job_id, success, error, token=token))


def lease_publication_guard(factory, job_id, token, heartbeat_lost):
    """Renew/check ownership before an external publication; reject ambiguous leases."""
    if heartbeat_lost.is_set():
        raise RuntimeError("Worker heartbeat lost before publication")
    try:
        with factory() as session:
            owned = renew(session, job_id, token=token)
    except Exception:
        heartbeat_lost.set()
        raise
    if not owned:
        heartbeat_lost.set()
        raise RuntimeError("Worker lease lost before publication")
    return True


def publish_terminal_report(root, job_id, *, kind, success, finalized, heartbeat_lost=False):
    """Only publish a terminal diagnostic after a confirmed database transition.

    An uncertain result is explicitly recorded as uncertain, never completed.
    """
    if kind not in ("mirror", "oci_replica"):
        return False
    from datetime import datetime, timezone

    state = "completed" if success and finalized and not heartbeat_lost else "failed" if finalized else "uncertain"
    write_report(
        root,
        job_id,
        {
            "status": state,
            "event": state,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    return state == "completed"


def stop_job_heartbeat(stop_event, thread, lost_event, *, timeout=5):
    """Stop heartbeat before committing terminal state; never trust a live thread."""
    stop_event.set()
    thread.join(timeout=timeout)
    if thread.is_alive():
        lost_event.set()
    return not lost_event.is_set()


def complete_and_report(factory, root, job, *, success, heartbeat_lost=False):
    """Persist terminal transition first; report an uncertain outcome on DB loss."""
    finalized = False
    try:
        finalized = finalize_owned_job(
            factory,
            job.id,
            job.lease_token,
            success=success and not heartbeat_lost,
            error=None if success and not heartbeat_lost else "Job execution failed or lease lost",
        )
    except Exception:
        logging.exception("Unable to finalize job %s; outcome uncertain", job.id)
    try:
        publish_terminal_report(
            root, job.id, kind=job.kind, success=success, finalized=finalized, heartbeat_lost=heartbeat_lost
        )
    except Exception:
        logging.exception("Unable to persist terminal diagnostics for job %s", job.id)
    return finalized and success and not heartbeat_lost


def run_queued_backup(settings, factory, *, engine=None, fencing_resource=None):
    """Protect a queued backup publication with the recovery writer barrier."""
    if (engine is None) != (fencing_resource is None):
        raise ValueError("Queued backup fencing engine and resource must be configured together")
    from .writer_fencing import coordinated_writer_lock

    guard = coordinated_writer_lock(engine, fencing_resource) if engine is not None else nullcontext(lambda: None)
    with guard as assert_lock:
        assert_lock()
        ident = create_backup(settings, factory)
        assert_lock()
        return ident


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=3)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    engine = make_engine(settings)
    factory = session_factory(engine)
    recovery_fence_resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
    if recovery_fence_resource is not None:
        from .writer_fencing import writer_lock_key

        writer_lock_key(recovery_fence_resource)
        if engine.dialect.name != "postgresql":
            raise RuntimeError("Recovery writer fencing requires PostgreSQL")
    shutdown_event = threading.Event()
    install_shutdown_handlers(shutdown_event)
    last_prune = 0.0
    last_schedule = 0.0
    while not shutdown_event.is_set():
        from .writer_fencing import WriterFenceBusy, coordinated_writer_lock

        barrier = (
            coordinated_writer_lock(engine, recovery_fence_resource)
            if recovery_fence_resource is not None
            else nullcontext(lambda: None)
        )
        try:
            with barrier:
                if time.monotonic() - last_schedule > 60:
                    try:
                        with factory() as scheduler_session:
                            enqueue_due(scheduler_session, settings.storage_root)
                    except Exception:
                        logging.exception("OCI replica periodic scheduling failed")
                    last_schedule = time.monotonic()
                if time.monotonic() - last_prune > 86400:
                    try:
                        prune_reports(settings.storage_root, older_than_days=30)
                    except (OSError, ValueError):
                        logging.exception("Mirror diagnostics retention failed")
                    last_prune = time.monotonic()
                if shutdown_event.is_set():
                    break
                with factory() as db:
                    job = claim(db, settings.max_concurrent_jobs)
                if job:
                    stop_heartbeat = threading.Event()
                    heartbeat_lost = threading.Event()

                    def heartbeat():
                        while not stop_heartbeat.wait(60):
                            try:
                                with factory() as session:
                                    if not renew(session, job.id, token=job.lease_token):
                                        heartbeat_lost.set()
                                        return
                            except Exception:
                                heartbeat_lost.set()
                                logging.exception("Job %s heartbeat lost", job.id)
                                return

                    thread = threading.Thread(target=heartbeat, daemon=True)
                    thread.start()
                    try:
                        if job.kind == "backup":
                            run_queued_backup(
                                settings,
                                factory,
                                **(
                                    {"engine": engine, "fencing_resource": recovery_fence_resource}
                                    if recovery_fence_resource is not None
                                    else {}
                                ),
                            )
                        elif job.kind == "mirror":
                            root = Path(settings.storage_root) / "mirrors"
                            definitions = load_config(root / "admin-mirrors.json")["mirrors"]
                            payload = json.loads(job.payload)
                            entry = next((m for m in definitions if m["name"] == payload.get("name")), None)
                            if entry is None:
                                raise ValueError("Mirror configuration no longer exists")

                            def on_progress(update):
                                write_report(
                                    settings.storage_root,
                                    job.id,
                                    {
                                        "status": "running",
                                        **update,
                                        "updated_at": datetime.now(timezone.utc).isoformat(),
                                    },
                                )

                            on_progress({"event": "started", "files": 0, "bytes_downloaded": 0})

                            def pre_publish():
                                if heartbeat_lost.is_set():
                                    return False
                                lock_guard()
                                return lease_publication_guard(factory, job.id, job.lease_token, heartbeat_lost)

                            with distributed_mirror_lock(engine, entry["name"]) as lock_guard:
                                result = run_mirror(
                                    entry,
                                    root,
                                    dry_run=payload.get("dry_run", True),
                                    progress=on_progress,
                                    pre_publish=pre_publish,
                                    publication_barrier=lambda: mirror_publication_barrier(
                                        factory, job.id, job.lease_token, entry["name"]
                                    ),
                                    **(
                                        {"fencing_engine": engine, "fencing_resource": recovery_fence_resource}
                                        if recovery_fence_resource is not None
                                        else {}
                                    ),
                                )
                            if heartbeat_lost.is_set():
                                raise RuntimeError("Mirror job heartbeat was lost")
                            on_progress(
                                {
                                    "event": "transfer_finished_pending_commit",
                                    "status": "running",
                                    "files": result["files"],
                                    "bytes_downloaded": result["bytes"],
                                }
                            )
                            logging.info("Mirror job %s finished: %s", job.id, json.dumps(result))
                        elif job.kind == "oci_replica":
                            payload = json.loads(job.payload)
                            name = payload["name"]
                            # Scheduled jobs always require a valid binding. Missing or
                            # malformed digests must never downgrade to manual semantics.
                            expected_digest = None
                            if payload.get("scheduled") is True:
                                import re

                                expected_digest = payload.get("definition_sha256")
                                if (
                                    not isinstance(expected_digest, str)
                                    or re.fullmatch(r"[0-9a-f]{64}", expected_digest) is None
                                ):
                                    raise ValueError("Scheduled OCI replica job lacks a valid definition digest")

                            def report(update):
                                write_report(
                                    settings.storage_root,
                                    job.id,
                                    {
                                        "status": "running",
                                        **update,
                                        "updated_at": datetime.now(timezone.utc).isoformat(),
                                    },
                                )

                            with distributed_mirror_lock(engine, "oci-" + name) as lock_guard:
                                lock_guard()

                                def publication_guard():
                                    if heartbeat_lost.is_set():
                                        raise RuntimeError("OCI replica job heartbeat lost before publication")
                                    lock_guard()
                                    lease_publication_guard(factory, job.id, job.lease_token, heartbeat_lost)

                                from .registry_store import worker_checkout

                                with worker_checkout(
                                    settings, write=not payload.get("dry_run", False), verify=publication_guard
                                ):
                                    result = replicate(
                                        settings.storage_root,
                                        name,
                                        dry_run=payload.get("dry_run", False),
                                        report=report,
                                        publication_guard=publication_guard,
                                        expected_definition_digest=expected_digest,
                                        **(
                                            {"fencing_engine": engine, "fencing_resource": recovery_fence_resource}
                                            if recovery_fence_resource is not None
                                            else {}
                                        ),
                                    )
                            if heartbeat_lost.is_set():
                                raise RuntimeError("OCI job heartbeat was lost")
                            report(
                                {
                                    "event": "transfer_finished_pending_commit",
                                    "status": "running",
                                    "bytes_downloaded": result.get("bytes_downloaded", 0),
                                }
                            )
                        else:
                            raise ValueError("Unsupported job kind")
                    except Exception:
                        logging.exception("Job %s failed", job.id)
                        healthy = stop_job_heartbeat(stop_heartbeat, thread, heartbeat_lost)
                        complete_and_report(
                            factory, settings.storage_root, job, success=False, heartbeat_lost=not healthy
                        )
                    else:
                        healthy = stop_job_heartbeat(stop_heartbeat, thread, heartbeat_lost)
                        if not complete_and_report(
                            factory, settings.storage_root, job, success=healthy, heartbeat_lost=not healthy
                        ):
                            logging.error("Job %s did not reach a confirmed successful terminal state", job.id)
        except WriterFenceBusy:
            if args.once:
                raise
            logging.info("Recovery capture active, queue admission suspended")
            shutdown_event.wait(args.interval)
            continue
        if not should_continue(shutdown_event=shutdown_event, once=args.once):
            return
        if not job:
            shutdown_event.wait(args.interval)


if __name__ == "__main__":
    main()
