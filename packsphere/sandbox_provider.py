"""In-process commercial fixtures. No payment, tax submission, network or durable state."""

import hashlib
import hmac
import json
import re
import time

KINDS = frozenset(
    {
        "subscription.started",
        "subscription.renewed",
        "subscription.failed",
        "subscription.cancelled",
        "refund",
        "invoice.accepted",
        "invoice.rejected",
    }
)
PLANS = frozenset({"starter", "team"})
MAX_BODY_BYTES = 2048
WINDOW_SECONDS = 300
_DOMAIN = b"packsphere.sandbox.v1."
_HEADER = re.compile(r"t=([1-9][0-9]{0,11}),v1=([0-9a-f]{64})")


class SandboxError(ValueError):
    """Invalid sandbox input, event or delivery."""


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _event(*, kind, tenant_id, subscription_id, reference, plan, amount_minor, currency, sequence):
    if (
        not isinstance(kind, str)
        or kind not in KINDS
        or not isinstance(plan, str)
        or plan not in PLANS
        or not isinstance(tenant_id, str)
        or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", tenant_id)
        or not isinstance(subscription_id, str)
        or not re.fullmatch(r"[0-9a-f]{32}", subscription_id)
        or not isinstance(reference, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", reference)
        or not isinstance(currency, str)
        or not re.fullmatch(r"[A-Z]{3}", currency)
        or type(sequence) is not int
        or not 1 <= sequence <= 2**31 - 1
        or type(amount_minor) is not int
        or not 0 <= amount_minor < 10**15
    ):
        raise SandboxError("Invalid sandbox event fields")
    # Identity stays stable across delivery retries, independent of the signing
    # key and payload amounts. The consumer must reject conflicts on the same ID.
    identity = _json([tenant_id, subscription_id, kind, reference])
    return {
        "id": "sbx_" + hashlib.sha256(_DOMAIN + identity).hexdigest(),
        "kind": kind,
        "sequence": sequence,
        "tenant_id": tenant_id,
        "subscription_id": subscription_id,
        "reference": reference,
        "plan": plan,
        "amount_minor": amount_minor,
        "currency": currency,
        "mode": "sandbox",
        "fiscal": False,
        "document_type": "NON_FISCAL",
        "verified_payment": False,
    }


def _seconds(now):
    if now is None:
        return int(time.time())
    if type(now) is not int or not 0 < now < 10**12:
        raise SandboxError("Invalid sandbox timestamp")
    return now


def _sign(secret, stamp, body):
    if isinstance(secret, str):
        try:
            secret = secret.encode("utf-8")
        except UnicodeError:
            raise SandboxError("Invalid sandbox signing key") from None
    if not isinstance(secret, bytes) or len(secret) < 32 or not secret.strip():
        raise SandboxError("Invalid sandbox signing key")
    message = _DOMAIN + str(stamp).encode("ascii") + b"." + body
    return hmac.digest(secret, message, "sha256").hex()


def canonical_body(**fields) -> bytes:
    """Rebuild provider bytes for journal reconciliation without signing them."""
    return _json(_event(**fields))


def issue(
    secret: str | bytes,
    *,
    kind: str,
    tenant_id: str,
    subscription_id: str,
    reference: str,
    plan: str = "starter",
    amount_minor: int = 0,
    currency: str = "EUR",
    sequence: int = 1,
    now: int | None = None,
) -> tuple[bytes, str]:
    """Produce canonical event bytes and one fresh simulated delivery signature."""
    body = _json(
        _event(
            kind=kind,
            tenant_id=tenant_id,
            subscription_id=subscription_id,
            reference=reference,
            plan=plan,
            amount_minor=amount_minor,
            currency=currency,
            sequence=sequence,
        )
    )
    stamp = _seconds(now)
    return body, f"t={stamp},v1={_sign(secret, stamp, body)}"


def verify(secret: str | bytes, body: bytes, signature: str, *, now: int | None = None) -> dict:
    """Authenticate raw bytes and timestamp. Durable replay prevention belongs to the consumer."""
    header = _HEADER.fullmatch(signature) if isinstance(signature, str) else None
    if not header or not isinstance(body, bytes) or not 0 < len(body) <= MAX_BODY_BYTES:
        raise SandboxError("Invalid sandbox delivery")
    stamp = int(header[1])
    if not hmac.compare_digest(_sign(secret, stamp, body), header[2]):
        raise SandboxError("Invalid sandbox signature")
    if abs(_seconds(now) - stamp) > WINDOW_SECONDS:
        raise SandboxError("Sandbox delivery outside time window")
    try:
        data = json.loads(body.decode("ascii"))
        event = _event(
            kind=data["kind"],
            tenant_id=data["tenant_id"],
            subscription_id=data["subscription_id"],
            reference=data["reference"],
            plan=data["plan"],
            amount_minor=data["amount_minor"],
            currency=data["currency"],
            sequence=data["sequence"],
        )
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise SandboxError("Invalid sandbox payload") from exc
    # Exact canonical comparison rejects duplicate keys, alternate types,
    # forged event IDs, unknown fields and altered NON_FISCAL annotations.
    if _json(event) != body:
        raise SandboxError("Invalid sandbox payload")
    return event
