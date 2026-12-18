import json
from pathlib import Path
from unittest.mock import patch
import pytest
from packsphere.oci_replica import load_definition, replicate, ReplicaError


@pytest.fixture
def definition(tmp_path):
    for name in ("src", "dst"):
        p = tmp_path / name
        p.write_text("secret")
        p.chmod(0o600)
    data = {
        "source_registry": "https://source.example",
        "source_repository": "sample/image",
        "source_reference": "stable",
        "source_token_file": str(tmp_path / "src"),
        "destination_token_file": str(tmp_path / "dst"),
        "destination_registry": "https://dest.example",
        "destination_tenant": "team",
        "destination_project": "project",
        "destination_tag": "stable",
    }
    root = tmp_path / "root"
    config = root / "oci-replicas"
    config.mkdir(parents=True)
    target = config / "replica.json"
    target.write_text(json.dumps(data))
    target.chmod(0o600)
    return root, target, data


def test_dry_run_never_contacts_registry(definition):
    root, _, _ = definition
    with patch("packsphere.oci_replica.pull_registry") as pull:
        assert replicate(root, "replica", dry_run=True)["dry_run"]
        pull.assert_not_called()


def test_replica_pulls_imports_and_cleans_staging(definition):
    root, _, _ = definition

    def fake_pull(base, repo, tag, path, **kw):
        path.mkdir()
        return {"bytes_downloaded": 123}

    with (
        patch("packsphere.oci_replica.pull_registry", side_effect=fake_pull) as pull,
        patch("packsphere.oci_replica.import_layout", return_value={"blobs": 2, "manifests": 1}) as imp,
    ):
        result = replicate(root, "replica")
    assert result["bytes_downloaded"] == 123 and result["blobs"] == 2
    assert not list((root / "oci-replica-staging").iterdir())
    assert imp.called and pull.called


def test_refuse_inline_credentials(definition):
    root, target, data = definition
    data["password"] = "bad"
    target.write_text(json.dumps(data))
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")


def test_refuse_permissive_token(definition):
    root, _, data = definition
    Path(data["source_token_file"]).chmod(0o644)
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")


def test_refuse_path_traversal(definition):
    root, _, _ = definition
    with pytest.raises(ReplicaError):
        load_definition(root, "../replica")


def test_failure_cleans_staging(definition):
    root, _, _ = definition
    with patch("packsphere.oci_replica.pull_registry", side_effect=RuntimeError("offline")):
        with pytest.raises(RuntimeError):
            replicate(root, "replica")
    assert not list((root / "oci-replica-staging").iterdir())
