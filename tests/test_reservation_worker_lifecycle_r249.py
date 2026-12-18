import threading
from unittest.mock import patch
import pytest
from packsphere import reservation_worker as worker


def test_one_shot_and_dry_run_propagated():
    with patch.object(worker, 'sweep', return_value={'expired': 2}) as run:
        results = []
        assert worker.run_loop(object(), once=True, dry_run=True, tenant_id=7,
                               on_result=results.append) == 1
        run.assert_called_once_with(run.call_args.args[0], tenant_id=7, limit=1000, dry_run=True)
        assert results == [{'expired': 2}]


def test_drain_after_inflight_sweep():
    stop = threading.Event()
    with patch.object(worker, 'sweep', side_effect=lambda *args, **kwargs: stop.set() or {'expired': 1}) as run:
        assert worker.run_loop(object(), stop_event=stop, sleep=lambda _: pytest.fail('must not sleep')) == 1
        assert run.call_count == 1


def test_stop_during_wait_prevents_new_cycle():
    stop = threading.Event()
    with patch.object(worker, 'sweep', return_value={'expired': 0}) as run:
        assert worker.run_loop(object(), stop_event=stop, sleep=lambda _: stop.set()) == 1
        assert run.call_count == 1


def test_stop_before_start():
    stop = threading.Event(); stop.set()
    with patch.object(worker, 'sweep') as run:
        assert worker.run_loop(object(), stop_event=stop) == 0
        run.assert_not_called()


@pytest.mark.parametrize('value', [0, True, 721, -1])
def test_reject_bad_interval(value):
    with pytest.raises(ValueError):
        worker.run_loop(object(), interval_hours=value)


def test_sweep_failure_is_not_reported_as_success():
    with patch.object(worker, 'sweep', side_effect=RuntimeError('db unavailable')):
        with pytest.raises(RuntimeError, match='db unavailable'):
            worker.run_loop(object(), once=True, on_result=lambda _: pytest.fail('false success'))
