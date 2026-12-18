"""Verify that local mutex remains held until the completed set is certified."""
from contextlib import contextmanager
from unittest.mock import patch

import pytest

from packsphere import coordinated_capture as cc


def _finish(target, *_args, **_kwargs):
    target.mkdir(mode=0o700)
    (target / 'recovery-set.json').write_text('attestation')
    return {'complete': True}


def test_final_freeze_certification_happens_inside_local_lock(tmp_path):
    target = tmp_path / 'capture'
    held = False
    checks = []

    @contextmanager
    def local_lock(_parent):
        nonlocal held
        held = True
        try:
            yield
        finally:
            held = False

    def freeze():
        checks.append(held)
        return True

    with patch.object(cc, '_exclusive_capture_parent', local_lock), \
         patch.object(cc, '_capture_locked', side_effect=_finish):
        cc.capture('db', 'artifacts', None, 'bucket', target,
                   freeze_assertion=freeze)
    assert checks == [False, True, False]
    assert (target / 'recovery-set.json').exists()


def test_lost_freeze_at_inside_lock_boundary_revokes_attestation(tmp_path):
    target = tmp_path / 'capture'
    calls = 0

    def freeze():
        nonlocal calls
        calls += 1
        return 'g1' if calls < 2 else 'g2'

    with patch.object(cc, '_capture_locked', side_effect=_finish):
        with pytest.raises(cc.CaptureError, match='not verifiably held'):
            cc.capture('db', 'artifacts', None, 'bucket', target,
                       freeze_assertion=freeze, expected_freeze_token='g1')
    assert calls == 2
    assert (target / '.capture-incomplete').exists()
    assert not (target / 'recovery-set.json').exists()


def test_local_lock_exit_failure_after_inside_check_revokes(tmp_path):
    target = tmp_path / 'capture'
    checks = 0

    @contextmanager
    def failing_exit(_parent):
        yield
        raise cc.CaptureError('local lock inode replaced')

    def freeze():
        nonlocal checks
        checks += 1
        return True

    with patch.object(cc, '_exclusive_capture_parent', failing_exit), \
         patch.object(cc, '_capture_locked', side_effect=_finish):
        with pytest.raises(cc.CaptureError, match='inode replaced'):
            cc.capture('db', 'artifacts', None, 'bucket', target,
                       freeze_assertion=freeze)
    assert checks == 2
    assert (target / '.capture-incomplete').exists()
    assert not (target / 'recovery-set.json').exists()
