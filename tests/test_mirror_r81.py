import io
import json
from unittest.mock import patch
import pytest
from packsphere.mirror import MirrorError, _http_files, _check_file_collision, MAX_MIRROR_FILES


class Response:
    def __init__(self, data, url):
        self.data = io.BytesIO(data)
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, n=-1):
        return self.data.read(n)


def test_manifest_cross_origin_redirect_rejected():
    with patch(
        "packsphere.mirror.urllib.request.urlopen",
        return_value=Response(b'{"files":[]}', "https://evil.example/mirror-index.json"),
    ):
        with pytest.raises(MirrorError, match="redirect"):
            list(_http_files({"protocol": "https", "url": "https://trusted.example/repo/"}))


def test_webdav_propfind_downgrade_rejected():
    with patch(
        "packsphere.mirror.urllib.request.urlopen",
        return_value=Response(b"<multistatus/>", "http://trusted.example/repo/"),
    ):
        with pytest.raises(MirrorError, match="redirect"):
            list(_http_files({"protocol": "webdavs", "url": "https://trusted.example/repo/"}))


def test_manifest_invalid_late_entry_never_yields():
    manifest = {"files": [{"path": "good.deb"}, {"path": "../bad"}]}
    with patch(
        "packsphere.mirror.urllib.request.urlopen",
        return_value=Response(json.dumps(manifest).encode(), "https://trusted.example/repo/mirror-index.json"),
    ):
        with pytest.raises(MirrorError):
            list(_http_files({"protocol": "https", "url": "https://trusted.example/repo/"}))


def test_manifest_duplicate_and_parent_collisions():
    for names in [["a", "a"], ["a", "a/b"], ["a/b", "a"]]:
        manifest = {"files": [{"path": x} for x in names]}
        with patch(
            "packsphere.mirror.urllib.request.urlopen",
            return_value=Response(json.dumps(manifest).encode(), "https://trusted.example/repo/mirror-index.json"),
        ):
            with pytest.raises(MirrorError, match="colliding"):
                list(_http_files({"protocol": "https", "url": "https://trusted.example/repo/"}))


def test_inventory_limit():
    paths = set()
    with patch("packsphere.mirror.MAX_MIRROR_FILES", 2):
        _check_file_collision(paths, "a")
        _check_file_collision(paths, "b")
        with pytest.raises(MirrorError, match="count limit"):
            _check_file_collision(paths, "c")
