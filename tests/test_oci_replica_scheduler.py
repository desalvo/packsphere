from unittest.mock import Mock
import pytest
from packsphere.oci_replica import validate_definition, ReplicaError
from packsphere.oci_replica_scheduler import enqueue_due

BASE = {
    "source_registry": "https://registry.example",
    "source_repository": "team/image",
    "source_reference": "stable",
    "destination_registry": "https://packsphere.example",
    "destination_tenant": "team",
    "destination_project": "image",
    "destination_tag": "stable",
    "interval_seconds": 600,
}


def test_schedule_bounds(monkeypatch, tmp_path):
    config = dict(BASE, source_token_file=str(tmp_path / "source"), destination_token_file=str(tmp_path / "target"))
    from packsphere import oci_replica

    monkeypatch.setattr(oci_replica.Path, "is_file", lambda self: True)
    monkeypatch.setattr(oci_replica.Path, "is_symlink", lambda self: False)
    monkeypatch.setattr(oci_replica.Path, "stat", lambda self: type("S", (), {"st_mode": 0o100600})())
    for seconds in (300, 600, 2592000):
        assert validate_definition({**config, "interval_seconds": seconds})["interval_seconds"] == seconds
    for seconds in (299, 2592001, 0, True, "600"):
        with pytest.raises(ReplicaError):
            validate_definition({**config, "interval_seconds": seconds})


def test_sqlite_schedule_disabled():
    db = Mock()
    db.bind.dialect.name = "sqlite"
    assert enqueue_due(db, "/missing") == []
    db.execute.assert_not_called()
