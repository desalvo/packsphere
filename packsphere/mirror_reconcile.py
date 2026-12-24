"""Offline, conservative mirror publication audit and state reconciliation.

Requires mirror writers to be stopped. Never changes CURRENT, snapshot bytes,
SHA256 inventories or database job states. Operator must validate queue history
before accepting a recovered publication as successful.
"""

from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import stat
from .mirror import MirrorError, safe_name, verify_snapshot
from .writer_fencing import configured_writer

_POINTER = re.compile(r"snapshot-[0-9a-f]{32}\Z")


def _read_regular(path: Path, *, required=True, max_bytes=4 * 1024 * 1024):
    """Read an immutable snapshot of a metadata file without following links."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        if not required:
            return None
        raise MirrorError("Required recovery file is missing")
    except OSError as exc:
        raise MirrorError("Unable to safely open recovery metadata") from exc
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
            raise MirrorError("Unsafe recovery metadata file")
        data = bytearray()
        while True:
            chunk = os.read(fd, min(65536, max_bytes + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > max_bytes:
                raise MirrorError("Recovery metadata exceeds size limit")
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ):
            raise MirrorError("Recovery metadata changed during inspection")
        return bytes(data)
    finally:
        os.close(fd)


def _json_metadata(path: Path, *, required=True):
    raw = _read_regular(path, required=required)
    if raw is None:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise MirrorError("Invalid recovery metadata JSON") from exc


def inspect_mirror(root: str | Path, name: str) -> dict:
    directory = Path(root) / safe_name(name)
    if directory.is_symlink() or not directory.is_dir():
        raise MirrorError("Mirror directory is absent or unsafe")
    pointer = directory / "CURRENT"
    target = _read_regular(pointer).decode("utf-8").strip()
    if not _POINTER.fullmatch(target):
        raise MirrorError("Invalid CURRENT pointer")
    inventory_file = directory / ("inventory-" + target[9:] + ".json")
    inventory = _json_metadata(inventory_file)
    verification = verify_snapshot(directory / target, inventory)
    intent_path = directory / ".publication-intent.json"
    intent = None
    intent = _json_metadata(intent_path, required=False)
    if intent is not None:
        if (
            not isinstance(intent, dict)
            or intent.get("version") != 1
            or intent.get("mirror") != name
            or not _POINTER.fullmatch(str(intent.get("next_snapshot", "")))
        ):
            raise MirrorError("Invalid pending publication intent")
    state_path = directory / "state.json"
    state = None
    state = _json_metadata(state_path, required=False)
    if state is not None:
        if not isinstance(state, dict) or state.get("mirror") != name:
            raise MirrorError("Invalid mirror state")
    state_target = state.get("snapshot") if state else None
    # Legacy state omitted snapshot; it cannot prove alignment with CURRENT.
    consistent = state is not None and state_target == target and state.get("status") in ("ok", "reconciled")
    return {
        "mirror": name,
        "current": target,
        "verified": True,
        "files": verification["files"],
        "bytes": verification["bytes"],
        "state_consistent": consistent,
        "state_snapshot": state_target,
        "reconciliation_required": not consistent or intent is not None,
        "pending_intent": intent is not None,
    }


def reconcile_state(root: str | Path, name: str, *, writers_stopped: bool = False) -> dict:
    if not writers_stopped:
        raise MirrorError("Stop all mirror writers and explicitly acknowledge --writers-stopped")
    with configured_writer() as verify:
        return _reconcile_state(root, name, verify)


def _reconcile_state(root, name, verify):
    report = inspect_mirror(root, name)
    if not report["reconciliation_required"]:
        report["state_reconciled"] = False
        return report
    directory = Path(root) / safe_name(name)
    # Require external exclusivity: do not quietly wait behind a live publisher.
    import fcntl

    lockfd = os.open(directory / ".mirror.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise MirrorError("Mirror writer is active") from exc
        report = inspect_mirror(root, name)
        if report["reconciliation_required"]:
            # Reconstructed metadata is explicitly marked and does not certify DB queue commits.
            state = {
                "mirror": name,
                "status": "reconciled",
                "snapshot": report["current"],
                "files": report["files"],
                "bytes": report["bytes"],
                "requires_queue_review": True,
            }
            from .mirror import _atomic_json

            verify()
            _atomic_json(directory / "state.json", state)
        # Explicitly acknowledged operator action under offline writer quiescence.
        # No implicit cleanup happens during normal mirror execution.
        if report["pending_intent"]:
            intent_file = directory / ".publication-intent.json"
            # Refuse to unlink a newly replaced intent between validation and cleanup.
            original = _read_regular(intent_file)
            current = _read_regular(intent_file)
            if current != original:
                raise MirrorError("Publication intent changed during reconciliation")
            verify()
            intent_file.unlink()
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        report["state_reconciled"] = report["reconciliation_required"]
        return report
    finally:
        os.close(lockfd)


def main(argv=None):
    p = argparse.ArgumentParser(description="Offline mirror snapshot/state verification (never rewrites CURRENT)")
    p.add_argument("--root", required=True)
    p.add_argument("--mirror", required=True)
    p.add_argument("--reconcile-state", action="store_true")
    p.add_argument("--writers-stopped", action="store_true")
    a = p.parse_args(argv)
    result = (
        reconcile_state(a.root, a.mirror, writers_stopped=a.writers_stopped)
        if a.reconcile_state
        else inspect_mirror(a.root, a.mirror)
    )
    print(json.dumps(result, sort_keys=True))
    return 0 if not result["reconciliation_required"] or a.reconcile_state else 2


if __name__ == "__main__":
    raise SystemExit(main())
