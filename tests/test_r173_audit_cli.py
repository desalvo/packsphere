from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from packsphere.audit_cli import build_parser, run
from packsphere.audit import event
from packsphere.db import Base, make_engine, session_factory, AuditRecord
from packsphere.config import Settings
from sqlalchemy import select

@pytest.fixture
def factory(tmp_path):
    settings = Settings(database_url=f'sqlite:///{tmp_path}/audit-cli.db',
                        jwt_secret='testing-secret-long-enough-to-pass-security-validation',
                        storage_root=str(tmp_path))
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    yield factory
    engine.dispose()

def parse(*args):
    return build_parser().parse_args(args)

def test_summary_pagination_and_tenant_isolation(factory):
    with factory() as db:
        event(db, actor_id=None, tenant_id=1, action='ok', resource='/a', method='GET', status_code=200)
        event(db, actor_id=None, tenant_id=2, action='bad', resource='/b', method='POST', status_code=403)
    assert run(parse('stats', '--tenant', '1'), factory)['total'] == 1
    assert run(parse('stats', '--outcome', 'denied'), factory)['total'] == 1
    assert run(parse('list', '--tenant', '1'), factory)['records'][0]['tenant_id'] == 1
    assert run(parse('list', '--tenant', '2'), factory)['total'] == 1
    with pytest.raises(ValueError):
        run(parse('list', '--tenant', '0'), factory)

def test_exclusive_private_csv_and_injection_protection(factory, tmp_path):
    with factory() as db:
        event(db, actor_id=None, action='ok', resource='=formula', method='GET', status_code=200)
    target = tmp_path / 'audit.csv'
    result = run(parse('export', str(target)), factory)
    assert result['bytes'] > 0
    assert "'=formula" in target.read_text()
    assert target.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        run(parse('export', str(target)), factory)
    link = tmp_path / 'symlink.csv'
    link.symlink_to(target)
    with pytest.raises(FileExistsError):
        run(parse('export', str(link)), factory)

def test_prune_preview_confirmation_and_date_validation(factory):
    with factory() as db:
        row = event(db, actor_id=None, action='old', resource='/old', method='GET', status_code=200)
        row.occurred_at = datetime.now(timezone.utc) - timedelta(days=400)
        db.commit()
    assert run(parse('prune'), factory)['eligible'] == 1
    with factory() as db:
        assert len(db.scalars(select(AuditRecord)).all()) == 1
    assert run(parse('prune', '--confirm'), factory)['deleted'] == 1
    with factory() as db:
        assert not db.scalars(select(AuditRecord)).all()
    with pytest.raises(SystemExit):
        parse('prune', '--before', '2020-01-01')
    with pytest.raises(ValueError):
        run(parse('prune', '--keep-latest', '-1'), factory)

def test_limit_and_csv_validations(factory, tmp_path):
    with pytest.raises(ValueError):
        run(parse('list', '--page-size', '101'), factory)
    with pytest.raises(ValueError):
        run(parse('export', str(tmp_path/'x'), '--max-rows', '10001'), factory)
    assert not (tmp_path/'x').exists()
