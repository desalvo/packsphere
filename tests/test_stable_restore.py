"""Offline restore rehearsal with local files and isolated database adapters."""

import json
import secrets
import sys
from unittest.mock import Mock, MagicMock
import pytest
import sqlalchemy
from packsphere import offline_bundle as bundle, artifact_snapshot, recovery_pg_evidence as pg


@pytest.fixture
def secret(tmp_path):
    p = tmp_path / "secret"
    p.write_text(secrets.token_hex(32))
    p.chmod(0o600)
    return p


def test_export_and_recover(tmp_path, monkeypatch, secret, capsys):
    def command(module, *args):
        monkeypatch.setattr(sys, "argv", [module.__name__, *map(str, args)])
        module.main()
        return json.loads(capsys.readouterr().out)

    db, store, archive, config, private, staged, output, env, artifacts = [
        tmp_path / p for p in "db.dump store archive config private staged output env artifacts".split()
    ]
    db.write_bytes(b"PGDMPdata")
    store.mkdir()
    (store / "asset").write_bytes(b"payload")
    config.write_text(json.dumps({"site_name": "Offline"}))
    private.write_text(json.dumps({"opaque": secrets.token_hex()}))
    private.chmod(0o600)
    command(artifact_snapshot, "create", store, artifacts)
    assert command(artifact_snapshot, "verify", artifacts)
    command(artifact_snapshot, "restore", artifacts, tmp_path / "copy")
    assert (tmp_path / "copy/asset").read_bytes() == b"payload"
    command(
        bundle,
        "create",
        db,
        store,
        archive,
        "--quiesced",
        "--configuration",
        config,
        "--secrets",
        private,
        "--secrets-passphrase-file",
        secret,
    )
    assert command(bundle, "verify", archive)["verified"]
    assert not command(bundle, "restore", archive, staged)["database_imported"]
    assert command(bundle, "inspect-restored", staged)
    assert not command(bundle, "stage-configuration", staged, output)["configuration_applied"]
    assert json.loads(output.read_text()) == json.loads(config.read_text())
    command(bundle, "decrypt-secrets", staged, env, "--passphrase-file", secret)
    assert json.loads(env.read_text()) == json.loads(private.read_text())
    with pytest.raises(SystemExit):
        command(bundle, "restore", archive, staged, "--postgres-target-url", "missing")
    for count, rows, expected in [
        ([1], b"ok", "not empty"),
        ([0], b"", "no objects"),
        ([0, 1], b"ok", "populated"),
        ([0, 0], b"ok", None),
    ]:
        engine = MagicMock()
        engine.connect.return_value.__enter__.return_value.execute.return_value.scalar_one.side_effect = count
        monkeypatch.setattr(bundle.shutil, "which", lambda _: "/bin/pg_restore")
        run = Mock(return_value=Mock(stdout=rows))

        def restore():
            return bundle.restore_postgres_bundle(
                archive,
                tmp_path / str(expected),
                "postgresql://test@localhost:5432/dr",
                source_url="postgresql://localhost/src",
                engine_factory=lambda _: engine,
                runner=run,
            )

        if expected:
            with pytest.raises(ValueError, match=expected):
                restore()
            assert run.call_count < 2
        else:
            assert restore()["activation_required"]
            assert "--single-transaction" in run.call_args.args[0]


@pytest.mark.parametrize("flag", ["--include-schema", "--all-tables", ""])
def test_snapshot_comparison(tmp_path, secret, monkeypatch, capsys, flag):
    engine = MagicMock()
    raw = engine.raw_connection.return_value
    cursor = raw.cursor.return_value
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **kw: engine)
    cursor.fetchone.return_value = ("local",)
    cursor.fetchall.side_effect = (
        [[("data",)], [("data", "id", 1, *[None] * 9)], [("seq", "integer", 1, 1, 100, 1, False, 1, 8)]] * 2
        if flag == "--include-schema"
        else [[("data",)]] * 2
    )
    cursor.fetchmany.side_effect = [[('{"id":1}',)], []] * 8
    args = ["postgresql://localhost/local", str(tmp_path / "evidence"), "--hmac-key-file", str(secret)]
    assert pg.main(["capture", *args, *([flag] if flag else [])]) == 0
    assert json.loads(capsys.readouterr().out)["captured"]
    assert pg.main(["verify", *args, "--require-database-match"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["rows"] == (1 if flag else 4)
    assert result["schema_equivalence_verified"] == (flag == "--include-schema")
    assert raw.rollback.call_count == 2 and engine.dispose.call_count == 2
    (tmp_path / "evidence").write_text('{"a":1,"a":2}')
    with pytest.raises(SystemExit):
        pg.main(["verify", *args])


@pytest.mark.parametrize(
    "tables,columns,rows",
    [([], [], []), ([("data",)], [], []), ([("data",)], [("unknown",)], []), ([("data",)], [], [(None,)])],
)
def test_incomplete_db_snapshot(monkeypatch, tables, columns, rows):
    engine = MagicMock()
    cursor = engine.raw_connection.return_value.cursor.return_value
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **kw: engine)
    cursor.fetchall.side_effect = [tables, columns]
    cursor.fetchmany.side_effect = [rows, []]
    with pytest.raises(ValueError):
        pg.snapshot("postgresql://localhost/local", all_tables=True, include_schema=True)
    engine.dispose.assert_called_once()


def test_pg_backup(tmp_path, monkeypatch, secret):
    from packsphere import backups as bk, backup_restore as br
    from types import SimpleNamespace

    pg_url = "postgresql://test:" + secret.read_text() + "@localhost:5432/"
    settings = SimpleNamespace(database_url=pg_url + "source", storage_backend="posix", backup_path=str(tmp_path))
    dump = tmp_path / "packsphere-db-20261225T123456Z-abcdef123456.dump"
    run = Mock(return_value=Mock(stdout=b"objects"))
    monkeypatch.setattr(bk.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(bk.subprocess, "run", run)
    assert bk.dump_database(settings, dump) == "dump"
    assert secret.read_text() not in str(run.call_args.args)
    factory = MagicMock()
    record = factory.return_value.__enter__.return_value.get
    record.return_value = None
    with pytest.raises(ValueError):
        br.inspect_postgres_backup(settings, factory, 1)
    dump.write_bytes(b"PGDMPdata")
    row = SimpleNamespace(state="ready", filename=dump.name, size=dump.stat().st_size, sha256=bk.checksum(dump))
    record.return_value = row
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value.execute.return_value.scalar_one.return_value = 0
    result = br.restore_postgres_to_empty_database(
        settings, factory, 1, pg_url + "dr", runner=run, engine_factory=lambda _: engine
    )
    assert result["restored"] and "--single-transaction" in run.call_args.args[0]
    run.return_value.stdout = b""
    with pytest.raises(ValueError, match="listing"):
        br.inspect_postgres_backup(settings, factory, 1, runner=run)
    dump.write_bytes(b"wrongdata")
    with pytest.raises(ValueError, match="mismatch"):
        br.inspect_postgres_backup(settings, factory, 1, runner=run)
    row.sha256 = bk.checksum(dump)
    with pytest.raises(ValueError, match="custom-format"):
        br.inspect_postgres_backup(settings, factory, 1, runner=run)
    monkeypatch.setattr(bk.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError):
        br.inspect_postgres_backup(settings, factory, 1)
    with pytest.raises(RuntimeError):
        bk.dump_database(settings, dump)
    with pytest.raises(RuntimeError):
        br.restore_postgres_to_empty_database(settings, factory, 1, pg_url + "dr")
    for url in ["sqlite:///:memory:", "mysql://localhost/db"]:
        settings.database_url = url
        with pytest.raises(RuntimeError):
            bk.dump_database(settings, dump)


def test_replication_stream(tmp_path, monkeypatch, secret):
    from packsphere import backups as bk, storage
    from types import SimpleNamespace

    config = SimpleNamespace(
        storage_backend="s3",
        backup_prefix="dr",
        backup_peer_urls=json.dumps(["https://one.example", "https://two.example"]),
        backup_peer_token=secret.read_text(),
    )
    obj = Mock()
    store = storage.S3Store("test", client=obj)
    monkeypatch.setattr(storage, "make_store", lambda cfg: store)
    path = tmp_path / "packsphere-db-20261225T123456Z-abcdef123456.dump"
    path.write_bytes(b"payload")
    obj.download_fileobj.side_effect = lambda bucket, key, out: out.write(b"payload")
    bk.write_file(config, path, path.name)
    obj.upload_fileobj.assert_called_once()

    def transport(request, timeout):
        from contextlib import nullcontext

        assert request.data.read() == b"payload"
        assert request.get_header("X-packsphere-sha256") == bk.checksum(path)
        return nullcontext(SimpleNamespace(status=201))

    assert len(bk.replicate_backup(config, path.name, transport=transport)) == 2
    bk.delete_file(config, path.name)
    obj.delete_object.assert_called_once_with(Bucket="test", Key="dr/" + path.name)
    config.backup_prefix = "../"
    with pytest.raises(ValueError):
        bk.write_file(config, path, path.name)
    with pytest.raises(ValueError):
        bk.write_file(config, path, "invalid")
    with pytest.raises(ValueError), bk.read_file(config, "invalid"):
        pytest.fail("unsafe name")


def test_read_only_probe(tmp_path, monkeypatch, secret, capsys):
    from packsphere import post_restore_smoke as smoke
    import io

    def response(request, timeout):
        data = {
            "/healthz": dict(status="ok"),
            "/api/info": dict(name="PackSphere", revision="333"),
            "/api/me": dict(username="admin"),
            "/api/tenants": [dict(slug="demo")],
            "/api/tenants/demo/artifacts": [],
        }
        r = io.BytesIO(json.dumps(data.get(request.selector, {})).encode())
        r.status = 200
        return r

    monkeypatch.setattr(smoke._SAFE_OPENER, "open", response)
    args = ["https://demo.example", "--token-file", str(secret), "--tenant", "demo", "--expected-revision"]
    assert smoke.main(args + ["333"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert smoke.main(args + ["332"]) == 2
    assert smoke.main(["bad"]) == 2
    monkeypatch.setattr(smoke, "_get", lambda *a, **kw: {})
    assert smoke.main(args + ["333"]) == 2


def test_rehearsal_commands(monkeypatch, tmp_path):
    from packsphere import recovery_drill as drill, recovery_run as run
    from test_drill_report_r176 import _result

    args = [str(tmp_path / name) for name in ["a", "b", "s3", "destination"]]
    report = str(tmp_path / "report")
    with pytest.raises(SystemExit):
        drill.main(args)
    monkeypatch.setattr(drill, "rehearse", Mock(return_value=_result()))
    assert drill.main([*args, "--report", report]) == 0
    assert drill.main(["verify-report", report]) == 0
    with pytest.raises(SystemExit):
        drill.main([*args, "--report", report])
    with pytest.raises(SystemExit):
        drill.main(["verify-report", report + "-absent"])
    for opts in ["--verify-remote", "--verify-only --resume", "--preflight-only --resume", "--resume"]:
        with pytest.raises(SystemExit):
            run.main([*args, *opts.split()])
    for option, operation in [
        ("--verify-only", "verify_staged"),
        ("--preflight-only", "preflight_only"),
        ("", "stage"),
    ]:
        op = Mock(return_value={"services_activated": False})
        monkeypatch.setattr(run, operation, op)
        assert run.main([*args, *option.split()]) in (0, None)
        op.assert_called_once()


def test_reject_unsafe_restore_inputs(tmp_path, secret):
    from packsphere import backup_catalog_auth as catalog

    data = tmp_path / "data"
    data.touch(mode=0o600)
    for check, values in [
        (bundle._passphrase, [b"x", b"x" * 8200]),
        (bundle._validated_configuration, [b"{", b"x" * (bundle.MAX_CONFIG_BYTES + 1)]),
        (bundle._secrets_json, [b"{", b"{}", b'{"item":1}', b"x" * (bundle.MAX_SECRETS_BYTES + 1)]),
    ]:
        for raw in values:
            data.write_bytes(raw)
            with pytest.raises(ValueError):
                check(data)
    for raw in [
        b"{}",
        b"x" * (2 * bundle.MAX_SECRETS_BYTES + 1),
        json.dumps(dict(format=bundle.SECRET_ENVELOPE, salt="", nonce="", ciphertext="")).encode(),
    ]:
        data.write_bytes(raw)
        with pytest.raises(ValueError):
            bundle._decrypt_secrets(data, secret)
    name = "packsphere-db-20261225T123456Z-abcdef123456.dump"
    row = {"name": name, "sha256": "a" * 64, "bytes": 1}
    for rows in [
        [{}],
        [row, row],
        [row] * 100001,
        *[[dict(row, **change)] for change in (dict(name=".."), dict(name="abc"), dict(bytes=0), dict(sha256="bad"))],
    ]:
        with pytest.raises(ValueError):
            catalog.validate_entries(dict(files=rows))
    for obj in [None, dict(files=[], authentication={})]:
        with pytest.raises(ValueError):
            catalog.canonical(obj)
    data.write_bytes(b'{"a":1,"a":2}')
    assert catalog.main([str(data), "--sign", "--key-file", str(secret)]) == 1


def test_staged_preflight(tmp_path):
    root = tmp_path / "root"
    db = root / "database.dump"
    art = root / "artifacts"

    def invalid():
        with pytest.raises(ValueError):
            bundle.inspect_staged_restore(root)

    invalid()
    root.mkdir()
    invalid()
    db.write_bytes(b"wrong")
    invalid()
    db.write_bytes(b"PGDMP")
    invalid()
    art.mkdir()
    (art / "loop").symlink_to(root)
    invalid()
    (art / "loop").unlink()
    for data in [b"{", b"{}", b"x" * (2 * bundle.MAX_SECRETS_BYTES + 1)]:
        (root / "secrets.enc").write_bytes(data)
        invalid()
    for src, dst in [
        (root / "secrets.enc", tmp_path / "wrong"),
        (db, db),
        (db, tmp_path / "missing/new"),
        (db, art / "nested"),
    ]:
        with pytest.raises((ValueError, FileExistsError)):
            bundle.create(src, art, dst, quiesced=True)
    with pytest.raises(ValueError):
        bundle.restore(tmp_path / "missing", tmp_path / "invalid/child")


@pytest.mark.parametrize("bad", ["order", "size", "format", "files", "count", "name", "length"])
def test_bad_archive_manifest(tmp_path, bad):
    import io
    import tarfile

    entry = dict(name="database.dump", size=0)
    files = dict(database=entry, artifacts={})
    doc = dict(format=bundle.FORMAT, quiesced_acknowledged=True, files=files)
    if bad == "order":
        first = "wrong"
    else:
        first = "MANIFEST.json"
    if bad == "format":
        doc["format"] = "invalid"
    if bad == "files":
        files.clear()
    if bad == "count":
        files["configuration"] = {}
    if bad == "name":
        entry["name"] = "bad"
    if bad == "length":
        entry["size"] = 3
    path = tmp_path / "bundle"
    raw = b"x" * 65537 if bad == "size" else json.dumps(doc).encode()
    with tarfile.open(path, "w") as archive:
        for name, data in [(first, raw), ("database.dump", b""), ("artifacts.tar", b"")]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    with pytest.raises(ValueError):
        bundle.verify(path)


def test_bucket_restore_guards(tmp_path):
    from packsphere import s3_bucket_configuration as cfg
    from test_s3_bucket_configuration_r112 import Client, Missing

    class Source(Client):
        def get_bucket_encryption(self, **kwargs):
            return dict(ServerSideEncryptionConfiguration={"Rules": []})

    class Empty(Client):
        def __getattr__(self, name):
            if name.startswith("get_"):
                raise Missing()
            return super().__getattr__(name)

    file = tmp_path / "config"
    src = Source()
    freeze = Mock()
    cfg.capture(src, "bucket", file, assert_freeze=freeze)
    assert freeze.called
    with pytest.raises(cfg.BucketConfigurationError):
        cfg.restore(src, "bucket", file, apply=True, allow_delete_absent=True)
    target = Empty()
    report = cfg.restore(target, "bucket", file, apply=True, allow_delete_absent=True)
    assert set(report["applied"]) == {"versioning", "policy", "encryption"}
    target.put_bucket_policy = Mock(side_effect=OSError)
    with pytest.raises(cfg.BucketConfigurationError, match="Partial"):
        cfg.restore(target, "bucket", file, apply=True, allow_delete_absent=True)
    target.get_bucket_policy = Mock(side_effect=OSError)
    with pytest.raises(cfg.BucketConfigurationError):
        cfg.restore(target, "bucket", file, apply=True, allow_delete_absent=True)
    with pytest.raises(cfg.BucketConfigurationError):
        cfg.compare_remote(target, "other", file)
    doc = json.loads(file.read_text())
    for change in [
        dict(bucket=""),
        dict(configuration={}),
        *[
            dict(configuration=dict(doc["configuration"], policy=entry))
            for entry in ({}, {"present": True}, {"present": True, "value": "bad"})
        ],
    ]:
        file.write_text(json.dumps({**doc, **change}))
        with pytest.raises(cfg.BucketConfigurationError):
            cfg.verify(file)
