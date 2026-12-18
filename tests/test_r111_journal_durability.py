"""r111: failure injection for journal cleanup and uncertain commits."""

from contextlib import contextmanager
import pytest
import packsphere.mirror as mirror

ENTRY = {"name": "durable", "protocol": "https", "url": "https://example.test/repo", "retain_snapshots": 1}


def download(entry, stage, budget, **kw):
    (stage / "artifact").write_bytes(b"contents")
    return 8


def test_post_pointer_barrier_failure_retains_intent_and_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(mirror, "_download_http", download)

    @contextmanager
    def failed_commit():
        yield
        raise OSError("simulated database disconnect on barrier exit")

    with pytest.raises(OSError, match="disconnect"):
        mirror.run_mirror(ENTRY, tmp_path, publication_barrier=failed_commit)
    folder = tmp_path / "durable"
    assert (folder / "CURRENT").exists()
    assert (folder / ".publication-intent.json").exists()
    assert (folder / (folder / "CURRENT").read_text().strip()).exists()
    with pytest.raises(mirror.MirrorError, match="Unresolved publication intent"):
        mirror.run_mirror(ENTRY, tmp_path)


def test_post_confirmation_pruning_requires_durable_journal_removal(tmp_path, monkeypatch):
    monkeypatch.setattr(mirror, "_download_http", download)
    first = mirror.run_mirror(ENTRY, tmp_path)
    folder = tmp_path / "durable"
    old = folder / first["snapshot"]
    original_fsync = mirror.os.fsync
    original_unlink = mirror.Path.unlink
    pending = {"journal_removed": False, "journal_dir_fsynced": False}

    def tracked_unlink(path, *args, **kwargs):
        if str(path).endswith(".publication-intent.json"):
            pending["journal_removed"] = True
        return original_unlink(path, *args, **kwargs)

    def tracked_fsync(fd):
        import os

        if pending["journal_removed"] and os.fstat(fd).st_mode & 0o170000 == 0o040000:
            pending["journal_dir_fsynced"] = True
        return original_fsync(fd)

    prune = mirror._prune_snapshots

    def guarded_prune(*args, **kwargs):
        assert pending["journal_dir_fsynced"], "pruning started before durable journal removal"
        return prune(*args, **kwargs)

    monkeypatch.setattr(mirror.Path, "unlink", tracked_unlink)
    monkeypatch.setattr(mirror.os, "fsync", tracked_fsync)
    monkeypatch.setattr(mirror, "_prune_snapshots", guarded_prune)
    second = mirror.run_mirror(ENTRY, tmp_path)
    assert second["snapshot"] != first["snapshot"]
    assert not old.exists()
    assert not (folder / ".publication-intent.json").exists()
