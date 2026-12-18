"""Race regression: late revocation must never follow a swapped capture path."""
import os
from unittest.mock import patch

from packsphere import coordinated_capture as cc


def _identity(path):
    info = path.stat()
    return info.st_dev, info.st_ino


def test_revoke_after_directory_swap_operates_on_original_inode(tmp_path):
    target = tmp_path / 'capture'
    target.mkdir()
    evidence = target / 'recovery-set.json'
    evidence.write_text('ours')
    original_dir = _identity(target)
    original_evidence = _identity(evidence)
    victim = tmp_path / 'victim'
    victim.mkdir()
    (victim / 'recovery-set.json').write_text('victim')
    original_open = cc.os.open
    swapped = False

    def open_then_swap(path, flags, *args, **kwargs):
        nonlocal swapped
        fd = original_open(path, flags, *args, **kwargs)
        if str(path) == str(target) and not swapped:
            swapped = True
            target.rename(tmp_path / 'moved')
            target.symlink_to(victim, target_is_directory=True)
        return fd

    with patch.object(cc.os, 'open', side_effect=open_then_swap):
        cc._revoke_late_completion(target, original_dir, original_evidence)

    assert swapped
    assert (victim / 'recovery-set.json').read_text() == 'victim'
    assert not (victim / '.capture-incomplete').exists()
    assert not (tmp_path / 'moved/recovery-set.json').exists()
    assert (tmp_path / 'moved/.capture-incomplete').exists()


def test_revoke_refuses_foreign_attestation_inode(tmp_path):
    target = tmp_path / 'capture'
    target.mkdir()
    evidence = target / 'recovery-set.json'
    evidence.write_text('ours')
    identity = _identity(evidence)
    evidence.rename(target / 'previous')
    evidence.write_text('replacement')
    cc._revoke_late_completion(target, _identity(target), identity)
    assert evidence.read_text() == 'replacement'
    assert (target / '.capture-incomplete').exists()


def test_revoke_does_not_follow_symlink_directory(tmp_path):
    victim = tmp_path / 'victim'
    victim.mkdir()
    (victim / 'recovery-set.json').write_text('keep')
    target = tmp_path / 'capture'
    target.symlink_to(victim, target_is_directory=True)
    cc._revoke_late_completion(target, _identity(victim),
                               _identity(victim / 'recovery-set.json'))
    assert (victim / 'recovery-set.json').read_text() == 'keep'
    assert not (victim / '.capture-incomplete').exists()
