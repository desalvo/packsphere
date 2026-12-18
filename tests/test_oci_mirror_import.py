import hashlib, json
from pathlib import Path
import pytest
from packsphere.oci_mirror_import import plan_oci_import, import_layout, ImportErrorOCI
from packsphere.mirror_fencing import distributed_mirror_lock, mirror_lock_key, MirrorBusy
from sqlalchemy import create_engine


def fixture(tmp_path):
    root = tmp_path / "layout"
    (root / "blobs" / "sha256").mkdir(parents=True)

    def add(data):
        b = data if isinstance(data, bytes) else json.dumps(data).encode()
        h = hashlib.sha256(b).hexdigest()
        (root / "blobs" / "sha256" / h).write_bytes(b)
        return {"mediaType": "application/octet-stream", "digest": "sha256:" + h, "size": len(b)}

    cfg = add(b"config")
    layer = add(b"layer")
    manifest = {"schemaVersion": 2, "config": cfg, "layers": [layer]}
    m = add(manifest)
    m["mediaType"] = "application/vnd.oci.image.manifest.v1+json"
    (root / "oci-layout").write_text(json.dumps({"imageLayoutVersion": "1.0.0"}))
    (root / "index.json").write_text(json.dumps({"manifests": [m]}))
    return root, m


def test_layout_graph_verified(tmp_path):
    root, _ = fixture(tmp_path)
    plan = plan_oci_import(root)
    assert len(plan["blobs"]) == 2 and len(plan["manifests"]) == 1
    assert import_layout(root, "https://registry.test", "tenant", "project", dry_run=True)["dry_run"]


def test_tamper_rejected(tmp_path):
    root, m = fixture(tmp_path)
    (root / "blobs" / "sha256" / m["digest"][7:]).write_text("corrupted")
    with pytest.raises(ImportErrorOCI):
        plan_oci_import(root)


def test_unsafe_layout_and_endpoint(tmp_path):
    root, _ = fixture(tmp_path)
    with pytest.raises(ImportErrorOCI):
        import_layout(root, "http://registry.test", "tenant", "project", dry_run=True)
    with pytest.raises(ImportErrorOCI):
        plan_oci_import(root, "../bad")


def test_missing_child_rejected(tmp_path):
    root, _ = fixture(tmp_path)
    paths = list((root / "blobs" / "sha256").iterdir())
    paths[0].unlink()
    with pytest.raises(ImportErrorOCI):
        plan_oci_import(root)


def test_fence_requires_postgresql():
    engine = create_engine("sqlite://")
    with pytest.raises(MirrorBusy):
        with distributed_mirror_lock(engine, "test"):
            pass
    with distributed_mirror_lock(engine, "test", required=False):
        pass
    assert mirror_lock_key("x") == mirror_lock_key("x") != mirror_lock_key("y")


def test_oci_api_import_calls_authenticated_registry(tmp_path, monkeypatch):
    import packsphere.oci_mirror_import as module

    root, _ = fixture(tmp_path)
    key = tmp_path / "token"
    key.write_text("exampletoken")
    key.chmod(0o600)
    calls = []

    class Reply:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    class Opener:
        def open(self, request, timeout):
            assert request.headers["Authorization"] == "Bearer exampletoken"
            calls.append((request.get_method(), request.full_url, request.data))
            return Reply()

    monkeypatch.setattr(module.urllib.request, "build_opener", lambda *args: Opener())
    result = module.import_layout(root, "https://registry.test", "tenant", "project", token_file=key)
    assert result["blobs"] == 2
    assert [a[0] for a in calls] == ["POST", "POST", "PUT", "PUT"]
    assert calls[-1][1].endswith("/manifests/latest")
