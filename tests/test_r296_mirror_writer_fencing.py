"""Mirror mutations must be enclosed by the cooperative recovery writer lock."""
from contextlib import contextmanager
from unittest.mock import patch
import pytest
from packsphere import mirror

ENTRY = {'name': 'test', 'protocol': 'https'}


def test_mirror_rejects_partial_fencing_without_mutating_root(tmp_path):
    root = tmp_path / 'mirrors'
    with pytest.raises(mirror.MirrorError, match='both engine and resource'):
        mirror.run_mirror(ENTRY, root, fencing_engine=object())
    assert not root.exists()
    with pytest.raises(mirror.MirrorError, match='both engine and resource'):
        mirror.run_mirror(ENTRY, root, fencing_resource='capture-all')
    assert not root.exists()


def test_mirror_holds_fence_for_entire_transfer_and_publication(tmp_path):
    active = []
    verified = []
    @contextmanager
    def fake_lock(engine, resource):
        assert engine == 'pg' and resource == 'capture-all'
        active.append(True)
        def check():
            assert active
            verified.append(True)
        try:
            yield check
        finally:
            active.pop()
    def fake_run(*args, **kwargs):
        assert active
        assert kwargs['pre_publish']() is True
        return {'status': 'ok'}
    with patch('packsphere.writer_fencing.coordinated_writer_lock', fake_lock), \
         patch.object(mirror, '_run_mirror_unfenced', side_effect=fake_run):
        result = mirror.run_mirror(ENTRY, tmp_path, fencing_engine='pg',
                                   fencing_resource='capture-all')
    assert result == {'status': 'ok'}
    assert len(verified) == 3
    assert not active


def test_mirror_lease_rejection_preserved_with_fencing(tmp_path):
    @contextmanager
    def fake_lock(*args):
        yield lambda: None
    with patch('packsphere.writer_fencing.coordinated_writer_lock', fake_lock), \
         patch.object(mirror, '_run_mirror_unfenced', side_effect=lambda *a, **kw: kw['pre_publish']()):
        assert mirror.run_mirror(ENTRY, tmp_path, fencing_engine='pg',
                                 fencing_resource='capture-all',
                                 pre_publish=lambda: False) is False


def test_mirror_capture_conflict_aborts_before_filesystem_changes(tmp_path):
    from packsphere.writer_fencing import WriterFenceBusy
    @contextmanager
    def blocked(*args):
        raise WriterFenceBusy('capture active')
        yield
    with patch('packsphere.writer_fencing.coordinated_writer_lock', blocked):
        with pytest.raises(WriterFenceBusy, match='capture active'):
            mirror.run_mirror(ENTRY, tmp_path/'mirrors', fencing_engine='pg',
                              fencing_resource='capture-all')
    assert not (tmp_path/'mirrors').exists()
