"""Package publication boundaries with isolated native tools."""

from pathlib import Path
import gzip
import json
from unittest.mock import Mock
import pytest
from packsphere import repositories as repo, oci_remote_pull, oci_mirror_import, oci_maintenance
from test_oci_remote_pull import make_graph, FakeOpener


@pytest.mark.parametrize("arch,kind", [("amd64", "apt"), ("all", "apt"), ("aarch64", "rpm")])
def test_native_indexes(tmp_path, monkeypatch, arch, kind):
    def execute(args, **kw):
        if args[0].endswith("dpkg-deb"):
            return Mock(stdout=arch)
        if args[1] == "packages":
            return Mock(stdout="Package: pkg\nArchitecture: " + arch + "\n\nPackage: foreign\nArchitecture: i386")
        if args[0].endswith("gpg"):
            Path(args[args.index("--output") + 1]).write_bytes(b"signed")
        if args[0].endswith("createrepo_c"):
            repodata = Path(args[-1]) / "repodata"
            repodata.mkdir()
            (repodata / "repomd.xml").write_bytes(b"index")
        return Mock(stdout="Suite: stable")

    verify = Mock()
    monkeypatch.setattr(repo, "verify_repository_signatures", verify)
    monkeypatch.setattr(repo.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(repo.subprocess, "run", execute)
    file = tmp_path / ("pkg.deb" if kind == "apt" else "pkg.rpm")
    file.write_bytes(b"package")
    args = [tmp_path, 1, "demo", kind, "stable", "lab"]
    result = repo.publish(*args, [(file.name, file)], "F" * 40)
    verify.assert_called_once()
    base = tmp_path / "repositories/1/demo" / kind / "stable/lab"
    generation = result["generation"]
    assert repo.current_generation(base) == generation
    folder = base / "generations" / generation
    if kind == "apt":
        data = folder / "dists/lab/main/binary-amd64/Packages.gz"
        assert gzip.decompress(data.read_bytes()) == f"Package: pkg\nArchitecture: {arch}\n\n".encode()
    for value in ("invalid", "f" * 32):
        with pytest.raises(repo.PublishError):
            repo.activate_generation(base, value)
    with pytest.raises(repo.PublishError):
        repo.prune_generations(base, keep=0)
    (folder / "extra").write_bytes(b"x")
    with pytest.raises(repo.PublishError):
        repo.verify_generation(base, generation)
    (folder / "SHA256SUMS").write_text("invalid")
    with pytest.raises(repo.PublishError):
        repo.verify_generation(base, generation)
    for pointer in ("invalid", "f" * 32):
        (base / "CURRENT").write_text(pointer)
        with pytest.raises(repo.PublishError):
            repo.current_generation(base)


def test_reject_package_before_activation(tmp_path, monkeypatch):
    file = tmp_path / "pkg.deb"
    file.write_bytes(b"content")
    args = [tmp_path, 1, "demo", "apt", "stable", "lab"]
    for changes in (dict(project=".."), dict(kind="bad"), dict(artifacts=[]), dict(gpg_fingerprint="not-valid")):
        options = dict(
            root=tmp_path,
            tenant_id=1,
            project="demo",
            kind="apt",
            channel="stable",
            distribution="lab",
            artifacts=[(file.name, file)],
        )
        with pytest.raises(repo.PublishError):
            repo._publish_unlocked(**{**options, **changes})
    for coords, opts in [(args, dict(fencing_engine=object())), ([tmp_path, 1, "..", "apt", "stable", "lab"], {})]:
        with pytest.raises(repo.PublishError):
            repo.rollback(*coords, "a" * 32, **opts)
    monkeypatch.setattr(repo.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(repo.subprocess, "run", Mock(side_effect=[Mock(stdout="bad"), OSError]))
    for _ in range(2):
        with pytest.raises(repo.PublishError):
            repo._deb_architecture(file)


def test_oci_tools(tmp_path, monkeypatch, capsys):
    graph, digest = make_graph()
    monkeypatch.setattr(oci_remote_pull, "build_opener", lambda *args: FakeOpener(graph))
    layout = str(tmp_path / "layout")
    assert oci_remote_pull.main(["https://registry.example", "org/image", "latest", layout]) == 0
    assert json.loads(capsys.readouterr().out)["root_digest"] == digest
    assert oci_mirror_import.main([layout, "https://registry.example", "default", "demo", "--dry-run"]) == 0
    assert json.loads(capsys.readouterr().out) == dict(blobs=2, manifests=1, tag="latest", dry_run=True)


@pytest.mark.parametrize("maintenance", [oci_maintenance.sweep, oci_maintenance.sweep_staging])
def test_maintenance_bounds(tmp_path, maintenance):
    from uuid import uuid4
    import time

    base = tmp_path / "oci"
    base.symlink_to(tmp_path)
    with pytest.raises(ValueError):
        maintenance(tmp_path)
    base.unlink()
    base.touch()
    with pytest.raises(ValueError):
        maintenance(tmp_path)
    base.unlink()
    for name in ["bad", "2/other", "1/other", "1/.unexpected", "1/lab/uploads", "1/lab/blobs/sha256"]:
        (base / name).mkdir(parents=True)
    for _ in range(2):
        (base / "1/lab/uploads" / f"{uuid4()}.part").write_bytes(b"old")
        (base / "1/lab/blobs/sha256" / f".upload-{uuid4()}").write_bytes(b"old")
    (base / "1/lab/uploads/bad.part").touch()
    (base / "1/lab/blobs/sha256/skip").touch()
    opts = dict(now=time.time() + 864000, dry_run=True, tenant_id=1, repository="lab")
    assert maintenance(tmp_path, limit=1, **opts)["limit_reached"]
    assert maintenance(tmp_path, max_reclaim_bytes=1, **opts)["skipped_budget"] == 2
    with pytest.raises(ValueError):
        maintenance(tmp_path, max_age_seconds=0)


def test_nested_oci_index(tmp_path, monkeypatch):
    objects, digest = make_graph()
    desc = dict(digest=digest, size=len(objects[digest]), mediaType="application/vnd.oci.image.manifest.v1+json")
    root = tmp_path / "out"

    def pull(payload, **kw):
        graph = {"tag": payload, **objects}
        monkeypatch.setattr(oci_remote_pull, "build_opener", lambda *args: FakeOpener(graph))
        return oci_remote_pull.pull_registry("https://registry.example", "org/image", "tag", root, **kw)

    for data in [
        b"{",
        b"{}",
        b'{"schemaVersion":2}',
        b'{"schemaVersion":2,"manifests":[]}',
        b'{"schemaVersion":2,"manifests":[{}]}',
        json.dumps(dict(schemaVersion=2, manifests=[dict(desc, size=1)])).encode(),
    ]:
        with pytest.raises(oci_remote_pull.PullError):
            pull(data)
        assert not root.exists()
    for kwargs in [dict(max_bytes=-1), dict(max_layer_bytes=-1), dict(max_bytes=len(objects[digest]) + 1)]:
        with pytest.raises(oci_remote_pull.PullError):
            pull(objects[digest], **kwargs)
    result = pull(json.dumps(dict(schemaVersion=2, manifests=[desc, desc])).encode())
    assert result["blobs"] == 2
    assert len(oci_mirror_import.plan_oci_import(root)["manifests"]) == 2
    original = json.loads((root / "index.json").read_text())
    for content in [
        dict(schemaVersion=1),
        {},
        dict(manifests=[{}]),
        dict(manifests=[dict(original["manifests"][0], mediaType="bad")]),
    ]:
        (root / "index.json").write_text(json.dumps(content))
        with pytest.raises(oci_mirror_import.ImportErrorOCI):
            oci_mirror_import.plan_oci_import(root)
    (root / "oci-layout").write_text("{}")
    with pytest.raises(oci_mirror_import.ImportErrorOCI):
        oci_mirror_import.plan_oci_import(root)
    with pytest.raises(oci_remote_pull.PullError):
        oci_remote_pull.pull_registry("https://registry.example", "org/image", "bad tag", tmp_path / "new")
    with pytest.raises(oci_remote_pull.PullError):
        oci_remote_pull.pull_registry("https://registry.example", "org/image", "latest", tmp_path / "absent/new")
