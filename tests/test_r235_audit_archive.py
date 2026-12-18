from copy import deepcopy
import pytest
from packsphere.audit import event
from packsphere.audit_evidence import snapshot_page, verify_page, verify_pages
from packsphere.audit_cli import build_parser, run
from packsphere.db import Base, make_engine, session_factory
from packsphere.config import Settings


def test_multiple_authenticated_pages_and_archive(tmp_path):
    engine = make_engine(
        Settings(database_url=f"sqlite:///{tmp_path}/db.sqlite", jwt_secret="x" * 40, storage_root=str(tmp_path))
    )
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    with factory() as db:
        for i in range(7):
            event(db, actor_id=None, tenant_id=1, action="test", resource="/x", method="POST", status_code=200)
        event(db, actor_id=None, tenant_id=2, action="test", resource="/y", method="POST", status_code=200)
        key = b"a" * 32
        pages = []
        cursor = 0
        through = None
        while True:
            page = snapshot_page(db, tenant_id=1, after_id=cursor, through_id=through, limit=3, key=key)
            pages.append(page)
            cursor = page["next_cursor"]
            through = page["through_id"]
            assert verify_page(page, key=key, require_authentication=True)["verified"]
            if not page["has_more"]:
                break
        assert verify_pages(pages, key=key, require_authentication=True)["count"] == 7
        for edit in ("remove", "gap", "tamper", "sig", "tenant"):
            bad = deepcopy(pages)
            if edit == "remove":
                bad.pop()
            elif edit == "gap":
                bad[1]["after_id"] += 1
            elif edit == "tamper":
                bad[0]["records"][0]["resource"] = "/changed"
            elif edit == "sig":
                bad[0]["hmac_sha256"] = "0" * 64
            else:
                bad[1]["tenant_id"] = 2
            with pytest.raises(ValueError):
                verify_pages(bad, key=key, require_authentication=True)
        keyfile = tmp_path / "key"
        keyfile.write_bytes(key)
        keyfile.chmod(0o600)
        archive = tmp_path / "archive.json"
        parser = build_parser()
        assert (
            run(
                parser.parse_args(
                    [
                        "archive-evidence",
                        str(archive),
                        "--tenant",
                        "1",
                        "--page-size",
                        "2",
                        "--hmac-key-file",
                        str(keyfile),
                    ]
                ),
                factory,
            )["count"]
            == 7
        )
        assert (
            run(
                parser.parse_args(
                    ["verify-archive", str(archive), "--hmac-key-file", str(keyfile), "--require-authentication"]
                ),
                factory,
            )["count"]
            == 7
        )
    engine.dispose()
