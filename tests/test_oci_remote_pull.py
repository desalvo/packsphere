import hashlib
import io
import json
import stat
from pathlib import Path
from urllib.parse import unquote
import pytest
from packsphere import oci_remote_pull as remote


def make_graph():
    layer = b"example-layer"
    config = b'{"architecture":"amd64","os":"linux"}'
    digest = lambda x: "sha256:" + hashlib.sha256(x).hexdigest()
    manifest = json.dumps(
        {
            "schemaVersion": 2,
            "config": {
                "mediaType": "application/vnd.oci.image.config.v1+json",
                "digest": digest(config),
                "size": len(config),
            },
            "layers": [
                {"mediaType": "application/vnd.oci.image.layer.v1.tar", "digest": digest(layer), "size": len(layer)}
            ],
        }
    ).encode()
    return {digest(manifest): manifest, digest(config): config, digest(layer): layer}, digest(manifest)


class FakeOpener:
    def __init__(self, objects):
        self.objects = objects

    def open(self, request, timeout):
        path = unquote(request.full_url).split("/")
        key = path[-1]
        if key == "latest":
            return io.BytesIO(next(v for k, v in self.objects.items() if v.startswith(b'{"schemaVersion"')))
        return io.BytesIO(self.objects[key])


def test_remote_pull_full_graph(monkeypatch, tmp_path):
    objects, root = make_graph()
    monkeypatch.setattr(remote, "build_opener", lambda *args: FakeOpener(objects))
    output = tmp_path / "layout"
    result = remote.pull_registry("https://registry.example", "org/image", "latest", output)
    assert result["root_digest"] == root
    assert result["blobs"] == 2
    from packsphere.oci_mirror_import import plan_oci_import

    assert plan_oci_import(output)["root"]["digest"] == root
    with pytest.raises(remote.PullError):
        remote.pull_registry("https://registry.example", "org/image", "latest", output)


def test_corrupt_blobs_refused(monkeypatch, tmp_path):
    objects, root = make_graph()
    objects = {**objects}
    objects[next(k for k, v in objects.items() if v == b"example-layer")] = b"corrupt"
    monkeypatch.setattr(remote, "build_opener", lambda *a: FakeOpener(objects))
    with pytest.raises(remote.PullError):
        remote.pull_registry("https://registry.example", "org/image", "latest", tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_limits_and_validation(monkeypatch, tmp_path):
    objects, root = make_graph()
    monkeypatch.setattr(remote, "build_opener", lambda *a: FakeOpener(objects))
    for endpoint in ["http://registry.example", "https://user:pass@registry.example", "https://registry.example/other"]:
        with pytest.raises(remote.PullError):
            remote.pull_registry(endpoint, "org/image", "latest", tmp_path / "bad")
    with pytest.raises(remote.PullError):
        remote.pull_registry("https://registry.example", "../bad", "latest", tmp_path / "bad")
    with pytest.raises(remote.PullError):
        remote.pull_registry("https://registry.example", "org/image", "latest", tmp_path / "bad", max_bytes=15)
    assert not (tmp_path / "bad").exists()


def test_token_file_restricted(tmp_path):
    p = tmp_path / "token"
    p.write_text("secret")
    p.chmod(0o644)
    with pytest.raises(remote.PullError):
        remote._token(p)
    p.chmod(0o600)
    assert remote._token(p) == "secret"
