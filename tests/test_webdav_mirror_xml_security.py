"""WebDAV mirror XML parser must fail closed on DTDs/entities and malformed data."""

from io import BytesIO

import pytest

from packsphere import mirror


class RemoteResponse(BytesIO):
    url = "https://example.test/dav/"


def _mock_listing(monkeypatch, payload):
    def urlopen(_request, *, timeout):
        assert timeout == 30
        return RemoteResponse(payload)

    monkeypatch.setattr(mirror.urllib.request, "urlopen", urlopen)


def _paths():
    return mirror._http_files({"protocol": "webdavs", "url": "https://example.test/dav/"})


def test_webdav_mirror_accepts_normal_namespace_listing(monkeypatch):
    _mock_listing(
        monkeypatch,
        b'<d:multistatus xmlns:d="DAV:"><d:response>'
        b'<d:href>https://example.test/dav/file.txt</d:href>'
        b"</d:response></d:multistatus>",
    )
    assert list(_paths()) == [("file.txt", "https://example.test/dav/file.txt", None)]


@pytest.mark.parametrize(
    "xml",
    [
        b'<!DOCTYPE d:multistatus [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        b'<d:multistatus xmlns:d="DAV:"><d:response>'
        b"<d:href>&xxe;</d:href></d:response></d:multistatus>",
        b'<!DOCTYPE d:multistatus><d:multistatus xmlns:d="DAV:"></d:multistatus>',
        b"<d:multistatus",
    ],
)
def test_webdav_mirror_rejects_unsafe_xml(monkeypatch, xml):
    _mock_listing(monkeypatch, xml)
    with pytest.raises(mirror.MirrorError, match="Unsafe or malformed WebDAV XML"):
        list(_paths())


def test_webdav_mirror_rejects_cross_origin_links(monkeypatch):
    _mock_listing(
        monkeypatch,
        b'<d:multistatus xmlns:d="DAV:"><d:response>'
        b"<d:href>https://attacker.example/file.txt</d:href>"
        b"</d:response></d:multistatus>",
    )
    with pytest.raises(mirror.MirrorError, match="Cross-origin"):
        list(_paths())
