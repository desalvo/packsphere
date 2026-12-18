import io
import pytest
from pathlib import Path
from packsphere import oci_remote_pull as remote
from test_oci_remote_pull import make_graph, FakeOpener


def test_streamed_blobs_without_buffering(monkeypatch, tmp_path):
    objects, root = make_graph()
    monkeypatch.setattr(remote, "build_opener", lambda *a: FakeOpener(objects))
    result = remote.pull_registry("https://registry.example", "org/image", "latest", tmp_path / "layout")
    assert result["root_digest"] == root
    assert (tmp_path / "layout" / "blobs" / "sha256").is_dir()


def test_failed_blob_download_does_not_publish(monkeypatch, tmp_path):
    objects, root = make_graph()
    target = next(k for k, v in objects.items() if v == b"example-layer")

    class Broken(io.BytesIO):
        def read(self, n=-1):
            raise OSError("transport interrupted")

    class Opener(FakeOpener):
        def open(self, request, timeout):
            if request.full_url.endswith(target):
                return Broken(objects[target])
            return super().open(request, timeout)

    monkeypatch.setattr(remote, "build_opener", lambda *a: Opener(objects))
    with pytest.raises(OSError, match="transport interrupted"):
        remote.pull_registry("https://registry.example", "org/image", "latest", tmp_path / "layout")
    assert not (tmp_path / "layout").exists()
    assert not list(tmp_path.glob(".oci-pull-*"))


def test_concurrent_destination_not_overwritten(monkeypatch, tmp_path):
    objects, root = make_graph()

    class RacingOpener(FakeOpener):
        def open(self, request, timeout):
            (tmp_path / "layout").mkdir(exist_ok=True)
            (tmp_path / "layout" / "sentinel").write_text("preserved")
            return super().open(request, timeout)

    monkeypatch.setattr(remote, "build_opener", lambda *a: RacingOpener(objects))
    with pytest.raises(remote.PullError, match="Atomic OCI publication failed"):
        remote.pull_registry("https://registry.example", "org/image", "latest", tmp_path / "layout")
    assert (tmp_path / "layout" / "sentinel").read_text() == "preserved"
