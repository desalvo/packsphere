"""r109: reject stale publishing views while holding the resource barrier."""

from contextlib import contextmanager
import pytest
from packsphere.mirror import run_mirror, MirrorError

ENTRY = {"name": "generation", "protocol": "https", "url": "https://example.test/repo"}


def test_stale_generation_is_rejected_before_pointer_swap(tmp_path, monkeypatch):
    import packsphere.mirror as mirror

    def download(entry, stage, budget, **kw):
        (stage / "artifact").write_bytes(b"new")
        return 3

    monkeypatch.setattr(mirror, "_download_http", download)
    run_mirror(ENTRY, tmp_path)
    folder = tmp_path / "generation"
    before = (folder / "CURRENT").read_bytes()

    @contextmanager
    def concurrently_changed():
        # Simulate a writer that entered while staging and won the shared lock.
        (folder / "CURRENT").write_bytes(b"snapshot-other\n")
        yield

    with pytest.raises(MirrorError, match="generation changed"):
        run_mirror(ENTRY, tmp_path, publication_barrier=concurrently_changed)
    assert (folder / "CURRENT").read_bytes() == b"snapshot-other\n"
    assert not (folder / ".publication-intent.json").exists()
    assert before != (folder / "CURRENT").read_bytes()


def test_new_uncertain_intent_blocks_swap(tmp_path, monkeypatch):
    import packsphere.mirror as mirror

    def download(entry, stage, budget, **kw):
        (stage / "artifact").write_bytes(b"ok")
        return 2

    monkeypatch.setattr(mirror, "_download_http", download)

    @contextmanager
    def concurrently_intent():
        (tmp_path / "generation" / ".publication-intent.json").write_text("{}")
        yield

    with pytest.raises(MirrorError, match="Concurrent or uncertain"):
        run_mirror(ENTRY, tmp_path, publication_barrier=concurrently_intent)
    assert not (tmp_path / "generation" / "CURRENT").exists()
