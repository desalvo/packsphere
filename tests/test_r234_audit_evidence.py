from copy import deepcopy
from datetime import timezone
import pytest
from packsphere.audit import event
from packsphere.audit_evidence import snapshot, verify
from packsphere.audit_cli import build_parser, run
from packsphere.db import Base, make_engine, session_factory
from packsphere.config import Settings


def test_audit_evidence_roundtrip_and_tampering(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/x.db",
        jwt_secret="secure-test-secret-0123456789-0123456789",
        storage_root=str(tmp_path),
    )
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    key = b"K" * 32
    with factory() as db:
        event(db, actor_id=None, tenant_id=1, action="test", resource="/a", method="POST", status_code=200)
        event(db, actor_id=None, tenant_id=2, action="test", resource="/b", method="POST", status_code=403)
        signed = snapshot(db, tenant_id=1, key=key)
        assert verify(signed, key=key, require_authentication=True)["count"] == 1
        assert verify(snapshot(db, tenant_id=1))["authenticated"] is False
        with pytest.raises(ValueError):
            verify(snapshot(db), require_authentication=True)
        with pytest.raises(ValueError):
            snapshot(db, limit=1)
    for change in ("data", "signature", "tenant", "duplicate"):
        tampered = deepcopy(signed)
        if change == "data":
            tampered["records"][0]["resource"] = "/altered"
        elif change == "signature":
            tampered["hmac_sha256"] = "0" * 64
        elif change == "tenant":
            tampered["records"][0]["tenant_id"] = 2
        else:
            tampered["records"].append(deepcopy(tampered["records"][0]))
            tampered["count"] += 1
        with pytest.raises(ValueError):
            verify(tampered, key=key)
    with pytest.raises(ValueError):
        verify(signed, key=b"Z" * 32)
    parser = build_parser()
    path = tmp_path / "evidence.json"
    keyfile = tmp_path / "key"
    keyfile.write_bytes(key)
    keyfile.chmod(0o600)
    assert (
        run(parser.parse_args(["evidence", str(path), "--tenant", "1", "--hmac-key-file", str(keyfile)]), factory)[
            "count"
        ]
        == 1
    )
    assert run(
        parser.parse_args(["verify-evidence", str(path), "--hmac-key-file", str(keyfile), "--require-authentication"]),
        factory,
    )["verified"]
    with pytest.raises(FileExistsError):
        run(parser.parse_args(["evidence", str(path)]), factory)
    engine.dispose()


def test_evidence_rejects_symlink_and_duplicate_json(tmp_path):
    from packsphere.audit_cli import build_parser, run

    parser = build_parser()
    source = tmp_path / "e.json"
    source.write_text('{"schema":1,"schema":2}')
    with pytest.raises(ValueError, match="Duplicate"):
        run(parser.parse_args(["verify-evidence", str(source)]), None)
    link = tmp_path / "link"
    link.symlink_to(source)
    with pytest.raises((OSError, ValueError)):
        run(parser.parse_args(["verify-evidence", str(link)]), None)
