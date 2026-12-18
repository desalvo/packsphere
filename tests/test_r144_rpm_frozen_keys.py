from pathlib import Path
import pytest
from packsphere import repositories as repo
from packsphere.signing_policy import SigningPolicy

KEY = "A" * 40


def test_rpm_trust_uses_same_frozen_file_even_if_origin_changes(monkeypatch, tmp_path):
    keys = tmp_path / "keys"
    keys.mkdir()
    original = keys / "trusted.asc"
    original.write_bytes(b"original public key")
    monkeypatch.setenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", str(keys))
    used = []

    def run(args, cwd=None):
        if args[0] == "gpg":
            frozen = Path(args[-1])
            used.append(frozen)
            assert frozen.read_bytes() == b"original public key"
            original.write_bytes(b"replaced after validation")
            return "pub:::::::::\nfpr:::::::::" + KEY + ":\n"
        if args[0] == "rpm":
            frozen = Path(args[-1])
            used.append(frozen)
            assert frozen.read_bytes() == b"original public key"
        return ""

    monkeypatch.setattr(repo, "_run", run)
    with repo._isolated_rpm_trust(SigningPolicy(frozenset({KEY}))):
        assert len(used) == 2 and used[0] == used[1]
        assert used[0] != original
    assert not used[0].exists()


def test_rpm_trust_rejects_empty_or_oversized_keys(monkeypatch, tmp_path):
    keys = tmp_path / "keys"
    keys.mkdir()
    original = keys / "trusted.asc"
    monkeypatch.setenv("PACKSPHERE_RPM_TRUSTED_KEY_DIR", str(keys))
    for content in (b"", b"a" * (1024 * 1024 + 1)):
        original.write_bytes(content)
        with pytest.raises(repo.PublishError, match="size"):
            with repo._isolated_rpm_trust(SigningPolicy(frozenset({KEY}))):
                pass
