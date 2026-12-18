"""Durable mirror publication intent crash windows and offline acknowledgement."""

from contextlib import contextmanager
import json
import pytest
from packsphere.mirror import MirrorError, run_mirror
from packsphere.mirror_reconcile import inspect_mirror, reconcile_state

ENTRY = {"name": "intent", "protocol": "https", "url": "https://example.invalid/repo"}


def stub(monkeypatch):
    import packsphere.mirror as module

    def download(entry, stage, budget, **kwargs):
        (stage / "pkg").write_bytes(b"durable")
        return 7

    monkeypatch.setattr(module, "_download_http", download)


def test_lease_failure_retains_intent_and_blocks_followup(tmp_path, monkeypatch):
    stub(monkeypatch)

    @contextmanager
    def lost():
        yield
        raise RuntimeError("database lost")

    with pytest.raises(RuntimeError, match="database lost"):
        run_mirror(ENTRY, tmp_path, publication_barrier=lost)
    mirror = tmp_path / "intent"
    intent = json.loads((mirror / ".publication-intent.json").read_text())
    assert intent["next_snapshot"] == (mirror / "CURRENT").read_text().strip()
    assert inspect_mirror(tmp_path, "intent")["pending_intent"] is True
    with pytest.raises(MirrorError, match="intent"):
        run_mirror(ENTRY, tmp_path)
    with pytest.raises(MirrorError, match="writers-stopped"):
        reconcile_state(tmp_path, "intent")
    assert reconcile_state(tmp_path, "intent", writers_stopped=True)["state_reconciled"]
    assert not (mirror / ".publication-intent.json").exists()
    assert run_mirror(ENTRY, tmp_path)["status"] == "ok"


def test_success_clears_intent(tmp_path, monkeypatch):
    stub(monkeypatch)
    run_mirror(ENTRY, tmp_path)
    assert not (tmp_path / "intent" / ".publication-intent.json").exists()
    assert inspect_mirror(tmp_path, "intent")["reconciliation_required"] is False


def test_invalid_intent_refused(tmp_path, monkeypatch):
    stub(monkeypatch)
    run_mirror(ENTRY, tmp_path)
    (tmp_path / "intent" / ".publication-intent.json").write_text('{"next_snapshot":"../../unsafe"}')
    with pytest.raises(MirrorError, match="intent"):
        run_mirror(ENTRY, tmp_path)
    with pytest.raises(MirrorError, match="Invalid pending"):
        inspect_mirror(tmp_path, "intent")
