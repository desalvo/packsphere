import json
from pathlib import Path
import pytest
from packsphere import oci_replica


def test_publication_guard_surrounds_remote_import(monkeypatch, tmp_path):
    sequence = []
    monkeypatch.setattr(
        oci_replica,
        "load_definition",
        lambda root, name: {
            "source_registry": "https://source.example",
            "source_repository": "t/p",
            "source_reference": "latest",
            "source_token_file": "/secret",
            "destination_registry": "https://dest.example",
            "destination_tenant": "t",
            "destination_project": "p",
            "destination_token_file": "/secret",
        },
    )

    def pull(*args, **kwargs):
        sequence.append("pull")
        return {"bytes_downloaded": 3}

    def publish(*args, **kwargs):
        sequence.append("import")
        return {"manifests": 1, "blobs": 1}

    monkeypatch.setattr(oci_replica, "pull_registry", pull)
    monkeypatch.setattr(oci_replica, "import_layout", publish)
    oci_replica.replicate(tmp_path, "a", publication_guard=lambda: sequence.append("guard"))
    assert sequence == ["pull", "guard", "import", "guard"]
    assert list((tmp_path / "oci-replica-staging").iterdir()) == []


def test_lost_lease_prevents_remote_import(monkeypatch, tmp_path):
    monkeypatch.setattr(
        oci_replica,
        "load_definition",
        lambda *a: {
            "source_registry": "https://source.example",
            "source_repository": "t/p",
            "source_reference": "latest",
            "source_token_file": "/secret",
            "destination_registry": "https://dest.example",
            "destination_tenant": "t",
            "destination_project": "p",
            "destination_token_file": "/secret",
        },
    )
    monkeypatch.setattr(oci_replica, "pull_registry", lambda *a, **kw: {"bytes_downloaded": 0})
    monkeypatch.setattr(oci_replica, "import_layout", lambda *a, **kw: pytest.fail("must not import"))

    def reject():
        raise RuntimeError("lease lost")

    with pytest.raises(RuntimeError, match="lease lost"):
        oci_replica.replicate(tmp_path, "a", publication_guard=reject)
    assert list((tmp_path / "oci-replica-staging").iterdir()) == []


def test_post_import_lease_loss_is_not_success(monkeypatch, tmp_path):
    monkeypatch.setattr(
        oci_replica,
        "load_definition",
        lambda *a: {
            "source_registry": "https://source.example",
            "source_repository": "t/p",
            "source_reference": "latest",
            "source_token_file": "/secret",
            "destination_registry": "https://dest.example",
            "destination_tenant": "t",
            "destination_project": "p",
            "destination_token_file": "/secret",
        },
    )
    monkeypatch.setattr(oci_replica, "pull_registry", lambda *a, **kw: {"bytes_downloaded": 2})
    published = []
    monkeypatch.setattr(
        oci_replica, "import_layout", lambda *a, **kw: published.append(True) or {"manifests": 1, "blobs": 1}
    )
    n = [0]

    def guard():
        n[0] += 1
        if n[0] == 2:
            raise RuntimeError("lost after publish")

    with pytest.raises(RuntimeError, match="lost after publish"):
        oci_replica.replicate(tmp_path, "a", publication_guard=guard)
    assert published and n[0] == 2


def test_dry_run_never_calls_guard(monkeypatch, tmp_path):
    monkeypatch.setattr(oci_replica, "load_definition", lambda *a: {})
    assert oci_replica.replicate(tmp_path, "a", dry_run=True, publication_guard=lambda: pytest.fail("guard called"))[
        "dry_run"
    ]
