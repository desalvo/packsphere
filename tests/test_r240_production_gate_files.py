import json
import os
from pathlib import Path

import pytest

from packsphere import production_gates as gate


def test_secure_read_rejects_symlink_and_hardlink(tmp_path):
    original = tmp_path / 'original'
    original.write_bytes(b'evidence')
    (tmp_path / 'link').symlink_to(original)
    os.link(original, tmp_path / 'hardlink')
    for path in (original, tmp_path / 'link', tmp_path / 'hardlink'):
        with pytest.raises((OSError, gate.ProductionGateError)):
            gate._read_private_file(path, 1024)


def test_private_key_permissions(tmp_path):
    key = tmp_path / 'key'
    key.write_bytes(b'x' * 32)
    key.chmod(0o600)
    assert gate._read_private_file(key, 4096, private=True) == b'x' * 32
    key.chmod(0o644)
    with pytest.raises(gate.ProductionGateError):
        gate._read_private_file(key, 4096, private=True)


def test_cli_rejects_duplicate_json_properties(tmp_path, capsys):
    evidence = tmp_path / 'evidence.json'
    evidence.write_text('{"repository_security":{},"repository_security":{}}')
    assert gate.main([str(evidence)]) == 2
    assert json.loads(capsys.readouterr().out)['ready'] is False


def test_cli_rejects_nonfinite_json(tmp_path):
    evidence = tmp_path / 'evidence.json'
    evidence.write_text('{"value":NaN}')
    assert gate.main([str(evidence)]) == 2


def test_cli_strict_fail_closed(tmp_path, capsys):
    evidence = tmp_path / 'evidence.json'
    evidence.write_text('{}')
    assert gate.main([str(evidence), '--strict']) == 2
    assert json.loads(capsys.readouterr().out)['ready'] is False
