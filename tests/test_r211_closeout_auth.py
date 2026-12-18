import json
import os
import pytest
from packsphere.billing_closeout import authenticate_closeout, verify_closeout
from packsphere.billing_closeout_cli import verify_file, read_hmac_key
from test_r210_closeout_semantics import sample

KEY = b"s" * 32


def test_legacy_and_strict_policy():
    assert verify_closeout(sample())
    with pytest.raises(ValueError, match="required"):
        verify_closeout(sample(), hmac_key=KEY, require_authentication=True)


def test_authenticated_round_trip(tmp_path):
    signed = authenticate_closeout(sample(), KEY)
    assert verify_closeout(signed, hmac_key=KEY, require_authentication=True)
    path = tmp_path / "closeout.json"
    path.write_text(json.dumps(signed))
    assert verify_file(path, hmac_key=KEY, require_authentication=True)["verified"]
    with pytest.raises(ValueError, match="key required"):
        verify_file(path)


def test_bad_key_or_mutation_rejected():
    signed = authenticate_closeout(sample(), KEY)
    with pytest.raises(ValueError, match="authentication failed"):
        verify_closeout(signed, hmac_key=b"t" * 32)
    signed["authentication"]["mac"] = "0" * 64
    with pytest.raises(ValueError, match="authentication failed"):
        verify_closeout(signed, hmac_key=KEY)


def test_unknown_auth_fields_rejected():
    signed = authenticate_closeout(sample(), KEY)
    signed["authentication"]["unexpected"] = "x"
    with pytest.raises(ValueError):
        verify_closeout(signed, hmac_key=KEY)


def test_key_file_permissions_and_symlink(tmp_path):
    keyfile = tmp_path / "secret"
    keyfile.write_bytes(KEY)
    keyfile.chmod(0o600)
    assert read_hmac_key(keyfile) == KEY
    keyfile.chmod(0o644)
    with pytest.raises(ValueError, match="Unsafe"):
        read_hmac_key(keyfile)
    alias = tmp_path / "link"
    alias.symlink_to(keyfile)
    with pytest.raises(OSError):
        read_hmac_key(alias)


def test_no_short_keys():
    with pytest.raises(ValueError):
        authenticate_closeout(sample(), b"bad")
