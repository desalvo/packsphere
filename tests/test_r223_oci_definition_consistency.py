"""Scheduled OCI jobs must not silently use changed definitions."""

import json
from datetime import datetime, timezone
from unittest.mock import Mock
import pytest
from packsphere import oci_replica, oci_replica_scheduler


def test_scheduler_embeds_canonical_config_digest(tmp_path, monkeypatch):
    directory = tmp_path / "oci-replicas"
    directory.mkdir()
    (directory / "example.json").write_text("{}")
    definition = {"interval_seconds": 600, "destination_tag": "stable"}
    monkeypatch.setattr(oci_replica_scheduler, "load_definition", lambda root, name: definition)
    db = Mock()
    db.bind.dialect.name = "postgresql"
    db.scalars.return_value = []
    db.add.side_effect = lambda job: setattr(job, "id", 17)
    assert oci_replica_scheduler.enqueue_due(db, tmp_path, now=datetime.now(timezone.utc)) == [17]
    payload = json.loads(db.add.call_args.args[0].payload)
    assert payload["definition_sha256"] == oci_replica.definition_digest(definition)
    assert "destination_tag" not in payload


def test_definition_digest_stable_across_key_order():
    assert oci_replica.definition_digest({"a": 1, "b": 2}) == oci_replica.definition_digest({"b": 2, "a": 1})
    assert oci_replica.definition_digest({"a": 1}) != oci_replica.definition_digest({"a": 2})


def test_scheduled_job_rejects_drift_before_remote_access(monkeypatch, tmp_path):
    original = {"source_registry": "https://registry.example", "destination_tag": "stable"}
    changed = dict(original, destination_tag="other")
    monkeypatch.setattr(oci_replica, "load_definition", lambda root, name: changed)
    with pytest.raises(oci_replica.ReplicaError, match="changed since scheduling"):
        oci_replica.replicate(tmp_path, "example", expected_definition_digest=oci_replica.definition_digest(original))
    assert not (tmp_path / "oci-replica-staging").exists()


def test_manual_dry_run_remains_backward_compatible(monkeypatch, tmp_path):
    monkeypatch.setattr(oci_replica, "load_definition", lambda root, name: {"destination_tag": "stable"})
    assert oci_replica.replicate(tmp_path, "example", dry_run=True)["dry_run"] is True


def test_scheduled_definition_rechecked_after_download(monkeypatch, tmp_path):
    original = {
        "destination_tag": "stable",
        "source_registry": "https://src.example",
        "source_repository": "a/b",
        "source_reference": "latest",
        "source_token_file": str(tmp_path / "source"),
        "destination_registry": "https://dst.example",
        "destination_tenant": "team",
        "destination_project": "project",
        "destination_token_file": str(tmp_path / "dst"),
    }
    changed = {"destination_tag": "other"}
    calls = {"n": 0}

    def loader(root, name):
        calls["n"] += 1
        return original if calls["n"] == 1 else changed

    monkeypatch.setattr(oci_replica, "load_definition", loader)

    def pull(*args, **kwargs):
        return {"bytes_downloaded": 42}

    importing = Mock(return_value={"manifests": 1, "blobs": 1})
    monkeypatch.setattr(oci_replica, "pull_registry", pull)
    monkeypatch.setattr(oci_replica, "import_layout", importing)
    with pytest.raises(oci_replica.ReplicaError, match="changed since scheduling"):
        oci_replica.replicate(tmp_path, "example", expected_definition_digest=oci_replica.definition_digest(original))
    importing.assert_not_called()
    assert list((tmp_path / "oci-replica-staging").iterdir()) == []


def test_scheduled_definition_unchanged_allows_publication(monkeypatch, tmp_path):
    definition = {
        "destination_tag": "stable",
        "source_registry": "https://src.example",
        "source_repository": "a/b",
        "source_reference": "latest",
        "source_token_file": str(tmp_path / "source"),
        "destination_registry": "https://dst.example",
        "destination_tenant": "team",
        "destination_project": "project",
        "destination_token_file": str(tmp_path / "dst"),
    }
    monkeypatch.setattr(oci_replica, "load_definition", lambda *_: definition)
    monkeypatch.setattr(oci_replica, "pull_registry", lambda *a, **kw: {"bytes_downloaded": 12})
    importer = Mock(return_value={"manifests": 1, "blobs": 1})
    monkeypatch.setattr(oci_replica, "import_layout", importer)
    result = oci_replica.replicate(
        tmp_path, "example", expected_definition_digest=oci_replica.definition_digest(definition)
    )
    assert result["bytes_downloaded"] == 12
    importer.assert_called_once()
