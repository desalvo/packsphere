import hashlib
import json
from packsphere.oci_layout_verify import main, verify


def fixture_layout(tmp_path):
    root = tmp_path / "layout"
    blob_dir = root / "blobs" / "sha256"
    blob_dir.mkdir(parents=True)
    (root / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}')

    def put(data):
        d = hashlib.sha256(data).hexdigest()
        (blob_dir / d).write_bytes(data)
        return {"digest": "sha256:" + d, "size": len(data)}

    config = put(b"{}")
    layer = put(b"layer")
    manifest = {
        "schemaVersion": 2,
        "config": dict(config, mediaType="application/vnd.oci.image.config.v1+json"),
        "layers": [dict(layer, mediaType="application/vnd.oci.image.layer.v1.tar")],
    }
    body = json.dumps(manifest, separators=(",", ":")).encode()
    top = put(body)
    top["mediaType"] = "application/vnd.oci.image.manifest.v1+json"
    (root / "index.json").write_text(json.dumps({"schemaVersion": 2, "manifests": [top]}))
    return root, blob_dir / layer["digest"][7:]


def test_verify_without_writing(tmp_path, capsys):
    root, _ = fixture_layout(tmp_path)
    before = sorted((str(p.relative_to(root)), p.read_bytes()) for p in root.rglob("*") if p.is_file())
    assert main([str(root)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["valid"] and result["manifests"] == 1 and result["blobs"] == 2
    assert sorted((str(p.relative_to(root)), p.read_bytes()) for p in root.rglob("*") if p.is_file()) == before


def test_modified_blob_rejected(tmp_path, capsys):
    root, blob = fixture_layout(tmp_path)
    blob.write_bytes(b"changed")
    assert main([str(root)]) == 1
    assert json.loads(capsys.readouterr().out)["valid"] is False


def test_missing_layout_and_invalid_tag(tmp_path, capsys):
    assert main([str(tmp_path / "missing")]) == 1
    capsys.readouterr()
    root, _ = fixture_layout(tmp_path)
    assert main([str(root), "--tag", "../bad"]) == 1


def test_no_registry_configuration_needed(tmp_path):
    root, _ = fixture_layout(tmp_path)
    assert verify(root)["root_digest"].startswith("sha256:")
