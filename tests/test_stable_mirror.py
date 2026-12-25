"""Remote inventory contracts, transfer bounds and publication checks."""

import io
import json
from pathlib import Path
import sys
from unittest.mock import Mock
import pytest
from packsphere import mirror as m
from packsphere import s3_recovery
from test_s3_recovery_r91 import Client, RestoreClient, key


@pytest.mark.parametrize("bad", ["x", "x/y", "x/y/z", "s/t", "s/t/u", "s/t/u/v/w"])
def test_order_independent_paths(bad):
    paths = m.FileIndex()
    for path in ("x/y", "x/yz", "x2", "s/t/u/v", "s/t/b/v", "s/t/u/va"):
        m._check_file_collision(paths, path)
    with pytest.raises(m.MirrorError, match="colliding"):
        m._check_file_collision(paths, bad)
    assert paths.count == 6


@pytest.mark.parametrize("protocol", ["ftp", "ftps"])
def test_ftp_tree(tmp_path, monkeypatch, protocol):
    ftp = Mock()
    monkeypatch.setattr(m.ftplib, "FTP_TLS" if protocol == "ftps" else "FTP", Mock(return_value=ftp))
    ftp.mlsd.side_effect = lambda path: (
        [(".", {}), ("..", {}), ("a", {"type": "dir"})] if path == "/repo" else [("b", {"type": "file"}), ("other", {})]
    )
    ftp.retrbinary.side_effect = lambda command, write: write(b"abc")
    entry = dict(protocol=protocol, url=protocol + "://files.example/repo", name="lab")
    events = []
    assert m._ftp_files(entry, tmp_path, 3, events.append) == 3
    assert (tmp_path / "a/b").read_bytes() == b"abc"
    assert [ev["event"] for ev in events] == ["transferring", "file"]
    assert ftp.prot_p.called == (protocol == "ftps")
    ftp.quit.assert_called_once()
    with pytest.raises(m.MirrorError, match="limit"):
        m._ftp_files(entry, tmp_path / "second", 2)
    for name in ("/absolute", "a/b", "bad\nname", ""):
        ftp.mlsd.side_effect = None
        ftp.mlsd.return_value = [(name, {"type": "file"})]
        with pytest.raises(m.MirrorError):
            m._ftp_files(entry, tmp_path, 3)
    ftp.mlsd.return_value = [("a", {"type": "dir"})]
    with pytest.raises(m.MirrorError, match="deep"):
        m._ftp_files(entry, tmp_path, 3)
    for url in ("ftp://user@files.example", "ftp://files.example/%0a", "ftp://files.example/../root"):
        with pytest.raises(m.MirrorError):
            m._ftp_files(dict(entry, url=url), tmp_path, 3)


def test_s3_inventory(tmp_path, monkeypatch):
    client = Mock()
    pages = client.get_paginator.return_value.paginate
    monkeypatch.setitem(sys.modules, "boto3", Mock(client=Mock(return_value=client)))
    client.download_file.side_effect = lambda b, k, path: Path(path).write_bytes(b"data")
    entry = dict(bucket="bucket", prefix="/test/", protocol="s3", name="s3")
    pages.return_value = [{}, dict(Contents=[dict(Key="test/"), dict(Key="test/pkg", Size=4)])]
    progress = []
    assert m.run_mirror(entry, tmp_path, dry_run=True, progress=progress.append)["files"] == 1
    assert progress[-1]["bytes_downloaded"] == 4
    pages.assert_called_once_with(Bucket="bucket", Prefix="test/")
    for kwargs in (dict(bucket=""), dict(endpoint_url="http://localhost"), dict(prefix="../other")):
        with pytest.raises(m.MirrorError):
            m._s3_files(dict(entry, **kwargs), tmp_path, 8)
    for name, n in [("other", 4), ("test/../pkg", 4), ("test/pkg", -1), ("test/pkg", 9), ("test/pkg", 3)]:
        pages.return_value = [dict(Contents=[dict(Key=name, Size=n)])]
        with pytest.raises(m.MirrorError):
            m._s3_files(entry, tmp_path, 8)


@pytest.mark.parametrize("protocol", ["rsync", "scp"])
def test_mirror_commands(tmp_path, monkeypatch, protocol, capsys):
    config = tmp_path / "config"

    def copy(cmd, **kwargs):
        assert cmd[0] == protocol and "--" in cmd and kwargs["check"]
        (Path(cmd[-1]) / "pkg").write_bytes(b"data")

    monkeypatch.setattr(m.subprocess, "run", copy)
    entry = dict(name="lab", source="remote:/data", protocol=protocol)
    config.write_text(json.dumps(dict(mirrors=[entry])))
    args = ["--config", str(config), "--root", str(tmp_path), "--once"]
    with pytest.raises(m.MirrorError):
        m.main([*args, "--verify-current"])
    for options in ([], ["--status"], ["--verify-current"]):
        assert m.main([*args, *options]) == 0
        assert json.loads(capsys.readouterr().out)
    assert m.main([*args, "--mirror", "other"]) == 0
    assert not capsys.readouterr().out
    for changes in (dict(source="-bad"), dict(max_bytes=2)):
        config.write_text(json.dumps(dict(mirrors=[dict(entry, **changes)])))
        assert m.main(args) == 1
    (tmp_path / "link").symlink_to(tmp_path / "pkg")
    with pytest.raises(m.MirrorError, match="symlink"):
        m._external(entry, tmp_path, 100000)


def test_webdav_tree(tmp_path, monkeypatch):
    entry = dict(url="https://files.example/path/", protocol="webdavs")

    def listing(path):
        body = "".join(f"<response><href>{h}</href></response>" for h in ("/path/", "/other/a", path))
        response = io.BytesIO(('<multistatus xmlns="DAV:">' + body + "</multistatus>").encode())
        response.url = entry["url"]
        return response

    monkeypatch.setattr(
        m, "_open_http", Mock(side_effect=[listing("/path/file"), listing("https://elsewhere.example/path/file")])
    )
    assert list(m._http_files(entry)) == [("file", entry["url"] + "file", None)]
    with pytest.raises(m.MirrorError):
        list(m._http_files(entry))


@pytest.mark.parametrize(
    "bad",
    [
        dict(max_bytes=0),
        dict(interval_seconds=False),
        dict(protocol="bad"),
        dict(retain_snapshots=-1),
        dict(tenant_slug="BAD"),
    ],
)
def test_bad_entry(tmp_path, bad):
    p = tmp_path / "config"
    p.write_text(json.dumps(dict(mirrors=[dict({"name": "test", "protocol": "s3"}, **bad)])))
    with pytest.raises(m.MirrorError):
        m.load_config(p)


def test_reconcile_cli(tmp_path, monkeypatch, capsys):
    payload = b"pkg"
    source = Client({key(payload): payload})
    target = RestoreClient({})
    backend = Mock()
    monkeypatch.setitem(sys.modules, "boto3", backend)
    out = str(tmp_path / "export")
    for args, clients in [
        (["export", "source", out], [source]),
        (["verify", out], []),
        (["verify-source", "source", out], [source]),
        (["restore", "dest", out], [target]),
        (["verify-target", "dest", out, "--strict"], [target]),
        (["reconcile", "source", "dest", out], [source, target]),
    ]:
        backend.client.side_effect = clients
        s3_recovery.main(args)
        assert json.loads(capsys.readouterr().out)
    target.objects.clear()
    for args, clients in [
        (["verify-target", "dest", out], [target]),
        (["reconcile", "source", "dest", out], [source, target]),
    ]:
        backend.client.side_effect = clients
        with pytest.raises(SystemExit) as exc:
            s3_recovery.main(args)
        assert exc.value.code == 1


def test_bad_sources_and_unsafe_metadata(tmp_path, monkeypatch):
    cfg = tmp_path / "config"
    with pytest.raises(m.MirrorError):
        m.load_config(cfg)
    for data in [{}, dict(mirrors=[None]), dict(mirrors=[dict(name=".bad")])]:
        cfg.write_text(json.dumps(data))
        with pytest.raises(m.MirrorError):
            m.load_config(cfg)
    cfg.chmod(0o644)
    entry = dict(name="lab", url="https://files.example/", protocol="https", token_file=str(cfg))
    with pytest.raises(m.MirrorError):
        m._secret(entry, "token")
    cfg.chmod(0o600)
    assert m._secret(entry, "token") == cfg.read_text().strip()
    with pytest.raises(m.MirrorError):
        list(m._http_files(dict(entry, url="http://files.example/")))
    for doc in [{}, dict(files=[None]), dict(files=[dict(path="a", sha256="bad")]), dict(files=[{}, {}])]:
        data = io.BytesIO(json.dumps(doc).encode())
        data.url = entry["url"]
        monkeypatch.setattr(m, "_open_http", Mock(return_value=data))
        monkeypatch.setattr(m, "MAX_MIRROR_FILES", 1)
        with pytest.raises(m.MirrorError):
            list(m._http_files(entry))
    for protocol in ["https", "webdavs"]:
        data = io.BytesIO(b"x" * (8 * 1024**2 + 1))
        data.url = entry["url"]
        monkeypatch.setattr(m, "_open_http", Mock(return_value=data))
        with pytest.raises(m.MirrorError, match="large"):
            list(m._http_files(dict(entry, protocol=protocol)))
    folder = tmp_path / "lab"
    folder.symlink_to(tmp_path)
    for op in [
        lambda: m.run_mirror(entry, tmp_path),
        lambda: m.run_mirror(entry, folder),
        lambda: m.mirror_status(tmp_path, "lab"),
        lambda: m.snapshot_inventory(folder),
    ]:
        with pytest.raises(m.MirrorError):
            op()
    folder.unlink()
    folder.mkdir()
    state = folder / "state.json"
    state.symlink_to(cfg)
    with pytest.raises(m.MirrorError):
        m._atomic_json(state, {})
    with pytest.raises(m.MirrorError):
        m.mirror_status(tmp_path, "lab")
    state.unlink()
    state.write_text("{}")
    with pytest.raises(m.MirrorError):
        m.mirror_status(tmp_path, "lab")
    with pytest.raises(m.MirrorError):
        m.run_mirror(entry, tmp_path)
    pointer = folder / "CURRENT"
    pointer.symlink_to(cfg)
    with pytest.raises(m.MirrorError):
        m._prune_snapshots(folder, 1)
    pointer.unlink()
    for name in ["bad", "snapshot-" + "f" * 32]:
        pointer.write_text(name)
        assert not m._reusable_snapshot(folder)
    (folder / ("inventory-" + "f" * 32 + ".json")).write_text("invalid")
    assert not m._reusable_snapshot(folder)


def test_download_progress_and_limits(tmp_path, monkeypatch):
    import hashlib

    entry = dict(url="https://files.example/", protocol="https")

    def response(*a, **kw):
        stream = io.BytesIO(b"data")
        stream.url = entry["url"] + "file"
        return stream

    monkeypatch.setattr(m, "_open_http", response)

    def download(folder, digest, limit, prior=None):
        monkeypatch.setattr(m, "_http_files", lambda _: [("file", entry["url"] + "file", digest)])
        trace = []
        m._download_http(entry, tmp_path / folder, limit, trace.append, previous=prior)
        return trace

    digest = hashlib.sha256(b"data").hexdigest()
    assert [row["event"] for row in download("ok", digest, 4)] == ["transferring", "file"]
    with pytest.raises(m.MirrorError, match="limit"):
        download("limit", digest, 3)
    with pytest.raises(m.MirrorError, match="checksum"):
        download("checksum", "b" * 64, 4)
    with pytest.raises(m.MirrorError, match="changed"):
        download("prior", digest, 4, (tmp_path / "ok", {"file": dict(sha256=digest, size=2)}))


def test_full_bucket_collisions_and_invalid_exports(tmp_path):
    s = s3_recovery
    for i, keys in enumerate([["a", "a/b"], ["a/b", "a"]]):
        with pytest.raises(s.RecoveryError, match="colliding"):
            s.export_s3(Client(dict.fromkeys(keys, b"pkg")), "b", tmp_path / str(i), all_namespaces=True)
    data = b"data"
    source = Client({key(data): data})
    folder = tmp_path / "copy"
    for mode in [True, False]:
        with pytest.raises(s.RecoveryError):
            s.export_s3(source, "b", folder, prefix="a", all_namespaces=mode)
    with pytest.raises(s.RecoveryError):
        s.verify_export(folder)
    with pytest.raises(s.RecoveryError):
        s.export_s3(source, "b", tmp_path / "limit", max_objects=0)
    with pytest.raises(s.RecoveryError):
        s._inventory_format(tmp_path)
    with pytest.raises(s.RecoveryError):
        s.verify_export(tmp_path)
    check = Mock()
    doc = s.export_s3(source, "b", folder, assert_freeze=check, verify_source_after=True)
    assert check.called
    manifest = folder / s.MANIFEST
    for change in [
        dict(format="bad"),
        dict(objects=None),
        dict(objects=[None]),
        dict(objects=doc["objects"] * 2),
        dict(total_bytes=0),
    ]:
        manifest.write_text(json.dumps({**doc, **change}))
        with pytest.raises(s.RecoveryError):
            s.verify_export(folder)
    for raw in ["{", "{}"]:
        manifest.write_text(raw)
        with pytest.raises(s.RecoveryError):
            s._inventory_format(folder)
    manifest.write_text(json.dumps(doc))
    for link in [tmp_path, tmp_path / "missing"]:
        extra = folder / "extra"
        extra.symlink_to(link)
        with pytest.raises(s.RecoveryError):
            s.verify_export(folder)
        extra.unlink()
