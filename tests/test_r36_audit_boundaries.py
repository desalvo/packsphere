"""Audit input boundaries and corruption safeguards."""

from datetime import datetime, timezone
from ipaddress import ip_address
import pytest
from packsphere.audit import clean_resource, validate_filters, normalized_ip, page, export_csv, configure, purge
from packsphere.db import Base, make_engine, session_factory
from packsphere.config import Settings
from packsphere.audit import query


@pytest.fixture
def session(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/audit36.db",
        jwt_secret="long-enough-secret-key-for-the-regression-suite",
        storage_root=str(tmp_path),
    )
    engine = make_engine(settings)
    Base.metadata.create_all(engine)
    with session_factory(engine)() as db:
        yield db
    engine.dispose()


@pytest.mark.parametrize("value", [0, -1, False, True, 1.2, "3", None, 101, 1001])
def test_reject_invalid_page_override(session, value):
    if value is None:
        assert page(session, query(session), page_size=value)["page_size"] == 10
    else:
        with pytest.raises(ValueError):
            page(session, query(session), page_size=value)


@pytest.mark.parametrize("value", [0, -1, False, True, 1.5, "5", 10001, 2**63])
def test_export_limit_validation(session, value):
    with pytest.raises(ValueError):
        export_csv(session, query(session), max_rows=value)


@pytest.mark.parametrize("value", [0, -1, False, True, 1.2, "5", 5001])
def test_invalid_purge_batch(session, value):
    with pytest.raises(ValueError):
        purge(session, batch_size=value)


@pytest.mark.parametrize("value", [-1, False, True, 1.2, "5", 10**10])
def test_invalid_purge_keep(session, value):
    with pytest.raises(ValueError):
        purge(session, keep_latest=value)


@pytest.mark.parametrize("value", [datetime(2020, 1, 1), "bad", None])
def test_invalid_current_time(session, value):
    if value is None:
        assert purge(session, now=value, dry_run=True)["deleted"] == 0
    else:
        with pytest.raises(ValueError):
            purge(session, now=value)


@pytest.mark.parametrize("value", [datetime(2020, 1, 1), "bad", 3])
def test_invalid_purge_cutoff(session, value):
    with pytest.raises(ValueError):
        purge(session, before=value)


@pytest.mark.parametrize("value", [False, True, 0, 36501, 1.5, "3", None])
def test_retention_bounds(session, value):
    if value is None:
        assert configure(session, days=value)["retention_days"] == 365
    else:
        with pytest.raises(ValueError):
            configure(session, days=value)


@pytest.mark.parametrize("value", [False, True, 0, 101, 1.5, "3", None])
def test_settings_page_bounds(session, value):
    if value is None:
        assert configure(session, page_size=value)["page_size"] == 10
    else:
        with pytest.raises(ValueError):
            configure(session, page_size=value)


@pytest.mark.parametrize("value", ["127.0.0.1", "::1", "2001:db8::1", "192.0.2.25"])
def test_valid_network_address(value):
    assert normalized_ip(value) == str(ip_address(value))


@pytest.mark.parametrize(
    "value", ["1.2.3.4, 5.6.7.8", "unknown", "127.0.0.1:1234", "", None, "bad\nheader", "localhost"]
)
def test_invalid_network_address(value):
    assert normalized_ip(value) == ""


@pytest.mark.parametrize(
    "value", ["/foo?secret=abc", "/foo#token=abc", "/password/123", "/token/abc", "/key?x=1", "/public\x00id"]
)
def test_resource_sanitized(value):
    result = clean_resource(value)
    assert "?" not in result and "#" not in result and "\x00" not in result


@pytest.mark.parametrize("value", [datetime(2025, 1, 1), "text", 3])
def test_invalid_filter_date(value):
    with pytest.raises(ValueError):
        validate_filters(since=value)
