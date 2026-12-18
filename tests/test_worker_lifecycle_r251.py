"""Graceful draining of OCI maintenance and mirror periodic workers."""

import signal
from types import SimpleNamespace

from packsphere import oci_maintenance, mirror


def test_oci_maintenance_finishes_cycle_on_shutdown(monkeypatch, tmp_path):
    observed = []
    handlers = {}
    monkeypatch.setattr(
        oci_maintenance, "Settings", lambda: SimpleNamespace(storage_backend="local", storage_root=str(tmp_path))
    )
    monkeypatch.setattr(oci_maintenance.signal, "getsignal", lambda sig: None)
    monkeypatch.setattr(oci_maintenance.signal, "signal", lambda sig, fn: handlers.__setitem__(sig, fn))

    def sweep(root, **kwargs):
        observed.append("cycle")
        handlers[signal.SIGTERM](signal.SIGTERM, None)
        return {"errors": 0}

    monkeypatch.setattr(oci_maintenance, "sweep", sweep)
    oci_maintenance.main(["--interval-hours", "1"])
    assert observed == ["cycle"]
    assert handlers[signal.SIGTERM] is None


def test_mirror_finishes_cycle_on_shutdown(monkeypatch, tmp_path):
    observed = []
    handlers = {}
    monkeypatch.setattr(mirror.signal, "getsignal", lambda sig: None)
    monkeypatch.setattr(mirror.signal, "signal", lambda sig, fn: handlers.__setitem__(sig, fn))
    monkeypatch.setattr(mirror, "load_config", lambda path: {"mirrors": [{"name": "demo", "interval_seconds": 100}]})
    monkeypatch.setattr(mirror, "mirror_status", lambda *args: {})

    def run(*args, **kwargs):
        observed.append("cycle")
        handlers[signal.SIGINT](signal.SIGINT, None)
        return {"status": "ok"}

    monkeypatch.setattr(mirror, "run_mirror", run)
    assert mirror.main(["--config", "ignored", "--root", str(tmp_path)]) is None
    assert observed == ["cycle"]
    assert handlers[signal.SIGINT] is None
