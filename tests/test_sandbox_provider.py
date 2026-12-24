"""Contract tests for offline sandbox event fixtures."""

import hmac
import json

import pytest

from packsphere.sandbox_provider import KINDS, SandboxError, issue, verify

KEY = b"local-sandbox-test" * 2
NOW = 1_800_000_000
REQUEST = dict(
    tenant_id="test-tenant",
    subscription_id="a" * 32,
    kind="subscription.started",
    reference="local_0001",
    amount_minor=1900,
)


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_offline_non_fiscal_delivery(kind):
    fields = {**REQUEST, "kind": kind, "plan": "team", "sequence": 12}
    body, signature = issue(KEY, now=NOW, **fields)
    event = verify(KEY.decode(), body, signature, now=NOW)
    assert fields.items() <= event.items()
    assert event["mode"] == "sandbox" and event["currency"] == "EUR"
    assert event["document_type"] == "NON_FISCAL"
    assert event["verified_payment"] is False and event["fiscal"] is False
    assert event["id"].startswith("sbx_") and len(event["id"]) == 68


def test_reissue_does_not_change_event_identity():
    raw, header = issue(KEY, now=NOW, **REQUEST)
    first = verify(KEY, raw, header, now=NOW)
    assert first["sequence"] == 1
    other, later = issue(KEY, now=NOW + 301, **REQUEST)
    assert other == raw and header != later
    assert verify(KEY, other, later, now=NOW + 301) == first
    for changes in (dict(sequence=2), dict(amount_minor=1999), dict(plan="team")):
        body, signature = issue(KEY, now=NOW, **(REQUEST | changes))
        assert body != raw and signature != header
        assert verify(KEY, body, signature, now=NOW)["id"] == first["id"]
    for change in (
        dict(tenant_id="other"),
        dict(subscription_id="b" * 32),
        dict(kind="refund"),
        dict(reference="local_0002"),
    ):
        body, signature = issue(KEY, now=NOW, **(REQUEST | change))
        assert verify(KEY, body, signature, now=NOW)["id"] != first["id"]


def test_verification_binds_raw_bytes_and_time():
    body, signature = issue(KEY, now=NOW, **REQUEST)
    for offset in (-300, 300):
        assert verify(KEY, body, signature, now=NOW + offset)
    for offset in (-301, 301):
        with pytest.raises(SandboxError, match="time window"):
            verify(KEY, body, signature, now=NOW + offset)
    for key, raw, header in (
        (KEY[::-1], body, signature),
        (KEY, body + b" ", signature),
        (KEY, body, signature.replace(str(NOW), str(NOW + 1))),
        (KEY, body, signature + "," + signature),
        (KEY, body, None),
        (KEY, b"x" * 2049, signature),
    ):
        with pytest.raises(SandboxError):
            verify(key, raw, header, now=NOW)


def test_authenticated_noncanonical_or_unsafe_payload_is_rejected():
    body, _ = issue(KEY, now=NOW, **REQUEST)
    for raw in (
        b"null",
        b"{}",
        b"{",
        b"\xff",
        body.replace(b'"fiscal":false', b'"fiscal":0'),
        body.replace(b'"mode":"sandbox"', b'"mode":"live"'),
        body.replace(b'"NON_FISCAL"', b'"FISCAL"'),
        body.replace(b'"sbx_', b'"forged_'),
        body.replace(b'"sequence":1', b'"sequence":1,"sequence":1'),
        body.replace(b'"sequence":1', b'"sequence":true'),
        json.dumps({**json.loads(body), "extra": 1}, separators=(",", ":"), sort_keys=True).encode(),
    ):
        mac = hmac.digest(KEY, b"packsphere.sandbox.v1.1800000000." + raw, "sha256").hex()
        with pytest.raises(SandboxError, match="payload"):
            verify(KEY, raw, f"t={NOW},v1={mac}", now=NOW)


@pytest.mark.parametrize(
    "invalid",
    [
        {"tenant_id": 1},
        {"tenant_id": "wrong/path"},
        {"subscription_id": "bad"},
        {"kind": "payment.real"},
        {"plan": "production"},
        {"reference": "short"},
        {"reference": "a" * 81},
        {"reference": "invalid!"},
        {"currency": "eur"},
        {"amount_minor": -1},
        {"amount_minor": 10**15},
        {"amount_minor": True},
        {"sequence": True},
        {"sequence": 0},
        {"sequence": 2**31},
        {"now": -1},
    ],
)
def test_bad_issue_parameters(invalid):
    with pytest.raises(SandboxError):
        issue(KEY, **(REQUEST | invalid))


def test_signing_requires_sandbox_key():
    for key in (None, b"short", " " * 40, chr(0xD800) * 32):
        with pytest.raises(SandboxError):
            issue(key, **REQUEST)
