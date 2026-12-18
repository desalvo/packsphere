import hashlib
import json
from pathlib import Path
import pytest
from packsphere.mirror import MirrorError, _validate_download_url, snapshot_inventory, verify_snapshot, main


def test_valid_download_url():
    _validate_download_url("https://example.com/repo/", "https://example.com/repo/pkg/file.deb")


@pytest.mark.parametrize(
    "target",
    [
        "http://example.com/repo/a",
        "https://evil.example/repo/a",
        "https://example.com/other/a",
        "https://example.com:444/repo/a",
        "https://example.com/repo/a#secret",
    ],
)
def test_reject_url_escape(target):
    with pytest.raises(MirrorError):
        _validate_download_url("https://example.com/repo/", target)


def test_snapshot_integrity_and_tamper(tmp_path):
    folder = tmp_path / "snapshot"
    folder.mkdir()
    (folder / "pkg").mkdir()
    (folder / "pkg/a").write_bytes(b"good")
    manifest = snapshot_inventory(folder)
    assert manifest["files"] == [{"path": "pkg/a", "size": 4, "sha256": hashlib.sha256(b"good").hexdigest()}]
    assert verify_snapshot(folder, manifest)["verified"]
    (folder / "pkg/a").write_bytes(b"evil")
    with pytest.raises(MirrorError):
        verify_snapshot(folder, manifest)


def test_detect_extra_file_and_symlink(tmp_path):
    folder = tmp_path / "snapshot"
    folder.mkdir()
    (folder / "a").write_bytes(b"a")
    manifest = snapshot_inventory(folder)
    (folder / "b").write_bytes(b"b")
    with pytest.raises(MirrorError):
        verify_snapshot(folder, manifest)
    (folder / "b").unlink()
    (folder / "b").symlink_to(folder / "a")
    with pytest.raises(MirrorError):
        snapshot_inventory(folder)


def test_cli_current_integrity(tmp_path, capsys):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    snap = mirror / ("snapshot-" + "a" * 32)
    snap.mkdir()
    (snap / "test.txt").write_text("hello")
    inv = snapshot_inventory(snap)
    (mirror / ("inventory-" + "a" * 32 + ".json")).write_text(json.dumps(inv))
    (mirror / "CURRENT").write_text(snap.name)
    config = tmp_path / "conf.json"
    config.write_text(
        json.dumps({"mirrors": [{"name": "mirror", "protocol": "https", "url": "https://example.com/repo/"}]})
    )
    assert main(["--config", str(config), "--root", str(tmp_path), "--verify-current"]) == 0
    assert '"verified": true' in capsys.readouterr().out
    (snap / "test.txt").write_text("tampered")
    with pytest.raises(MirrorError):
        main(["--config", str(config), "--root", str(tmp_path), "--verify-current"])
