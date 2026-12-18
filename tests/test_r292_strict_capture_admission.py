"""Strict capture refuses incomplete safety configuration before any I/O."""
from unittest.mock import patch

import pytest

from packsphere import coordinated_capture as cc


def invoke(tmp_path, **overrides):
    key = tmp_path / 'attestation.key'
    key.write_bytes(b'k' * 32)
    key.chmod(0o600)
    arguments = dict(attestation_hmac_key_file=key, freeze_assertion=lambda: 'epoch-1',
                     expected_freeze_token='epoch-1',
                     verify_local_sources=True,
                     distributed_lock_engine=object(),
                     distributed_lock_resource='production-tenant',
                     require_strict_fencing=True)
    arguments.update(overrides)
    return cc.capture('db', 'artifacts', object(), 'bucket',
                      tmp_path / 'recovery', **arguments)


@pytest.mark.parametrize('override,fragment', [
    ({'expected_freeze_token': None}, 'generation token'),
    ({'expected_freeze_token': True}, 'generation token'),
    ({'verify_local_sources': False}, 'source inventory'),
    ({'distributed_lock_engine': None}, 'distributed lock'),
    ({'distributed_lock_resource': None}, 'resource identity'),
    ({'distributed_lock_resource': '  '}, 'resource identity'),
])
def test_strict_preflight_rejects_incomplete_configuration_before_io(tmp_path, override, fragment):
    with patch.object(cc, '_capture_locked', side_effect=AssertionError('capture started')):
        with pytest.raises(cc.CaptureError, match=fragment):
            invoke(tmp_path, **override)
    assert not (tmp_path / 'recovery').exists()


def test_strict_preflight_accepts_complete_configuration(tmp_path):
    # A fully configured capture reaches the lock layer, proving admission
    # without claiming that the caller's external writer freeze is effective.
    with patch.object(cc, 'distributed_mirror_lock', side_effect=RuntimeError('lock layer reached')):
        with pytest.raises(RuntimeError, match='lock layer reached'):
            invoke(tmp_path)
    assert not (tmp_path / 'recovery').exists()


def test_legacy_opt_in_is_backward_compatible(tmp_path):
    with patch.object(cc, '_capture_locked', side_effect=AssertionError('capture started')):
        with patch.object(cc, '_exclusive_capture_parent', side_effect=RuntimeError('local lock reached')):
            with pytest.raises(RuntimeError, match='local lock reached'):
                cc.capture('db', 'artifacts', object(), 'bucket', tmp_path / 'recovery',
                           freeze_assertion=lambda: True)
