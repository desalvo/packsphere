"""Replicas must reject swapped, linked and oversized configuration files."""

import json
from pathlib import Path
import pytest
from packsphere.oci_replica import load_definition, ReplicaError


def setup(tmp_path):
    root = tmp_path / "root"
    folder = root / "oci-replicas"
    folder.mkdir(parents=True)
    for name in ("source", "destination"):
        f = tmp_path / name
        f.write_text("token")
        f.chmod(0o600)
    definition = dict(
        source_registry="https://source.example",
        source_repository="a/b",
        source_reference="latest",
        source_token_file=str(tmp_path / "source"),
        destination_registry="https://dest.example",
        destination_tenant="team",
        destination_project="project",
        destination_token_file=str(tmp_path / "destination"),
        interval_seconds=600,
    )
    target = folder / "replica.json"
    target.write_text(json.dumps(definition))
    target.chmod(0o600)
    return root, target


def test_private_definition_loads(tmp_path):
    root, _ = setup(tmp_path)
    assert load_definition(root, "replica")["interval_seconds"] == 600


def test_symlink_config_rejected(tmp_path):
    root, target = setup(tmp_path)
    external = tmp_path / "external.json"
    target.rename(external)
    target.symlink_to(external)
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")


def test_symlink_parent_rejected(tmp_path):
    root, target = setup(tmp_path)
    folder = root / "oci-replicas"
    moved = tmp_path / "moved"
    folder.rename(moved)
    folder.symlink_to(moved, target_is_directory=True)
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")


def test_hardlinked_config_rejected(tmp_path):
    root, target = setup(tmp_path)
    import os

    os.link(target, tmp_path / "alias.json")
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")


def test_oversized_config_rejected(tmp_path):
    root, target = setup(tmp_path)
    target.write_bytes(b" " * (64 * 1024 + 1))
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")


def test_permissive_config_rejected(tmp_path):
    root, target = setup(tmp_path)
    target.chmod(0o644)
    with pytest.raises(ReplicaError):
        load_definition(root, "replica")
