"""OCI import pins the bytes actually uploaded and rejects unsafe input."""

import hashlib
import pytest
from packsphere import oci_mirror_import as m
from test_oci_mirror_import import fixture


def test_replaced_blob_after_planning_is_rejected(tmp_path, monkeypatch):
    root, _ = fixture(tmp_path)
    token = tmp_path / "token"
    token.write_text("safe")
    token.chmod(0o600)
    real = m.plan_oci_import

    def swap(root, tag="latest"):
        plan = real(root, tag)
        desc = plan["blobs"][0]
        path = root / "blobs" / "sha256" / desc["digest"][7:]
        path.write_bytes(b"evil!!")
        return plan

    monkeypatch.setattr(m, "plan_oci_import", swap)

    class Opener:
        def open(self, request, timeout):
            pytest.fail("no remote write is allowed for corrupted bytes")

    monkeypatch.setattr(m.urllib.request, "build_opener", lambda *args: Opener())
    with pytest.raises(m.ImportErrorOCI, match="digest|changed"):
        m.import_layout(root, "https://registry.example", "tenant", "project", token_file=token)


def test_symlinked_blob_rejected(tmp_path):
    root, _ = fixture(tmp_path)
    desc = m.plan_oci_import(root)["blobs"][0]
    path = root / "blobs" / "sha256" / desc["digest"][7:]
    target = tmp_path / "target"
    target.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(target)
    with pytest.raises(m.ImportErrorOCI):
        m._verified_blob_bytes(root, desc["digest"], desc["size"])


def test_bad_http_status_rejected(tmp_path, monkeypatch):
    root, _ = fixture(tmp_path)
    token = tmp_path / "token"
    token.write_text("safe")
    token.chmod(0o600)

    class Response:
        status = 403

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    class Opener:
        def open(self, request, timeout):
            return Response()

    monkeypatch.setattr(m.urllib.request, "build_opener", lambda *args: Opener())
    with pytest.raises(m.ImportErrorOCI, match="rejected"):
        m.import_layout(root, "https://registry.example", "tenant", "project", token_file=token)


def test_token_file_size_and_permissions(tmp_path, monkeypatch):
    root, _ = fixture(tmp_path)
    token = tmp_path / "token"
    token.write_bytes(b"x" * 4097)
    token.chmod(0o600)
    with pytest.raises(m.ImportErrorOCI, match="Unsafe registry token"):
        m.import_layout(root, "https://registry.example", "tenant", "project", token_file=token)
    token.write_bytes(b"hello")
    token.chmod(0o644)
    with pytest.raises(m.ImportErrorOCI):
        m.import_layout(root, "https://registry.example", "tenant", "project", token_file=token)


def test_descriptor_too_large_rejected(tmp_path):
    root, _ = fixture(tmp_path)
    desc = m.plan_oci_import(root)["blobs"][0]
    with pytest.raises(m.ImportErrorOCI):
        m._verified_blob_bytes(root, desc["digest"], m.MAX_IMPORT_BLOB + 1)
