"""Deterministic, explicitly NON-FISCAL billing previews with tamper evidence.

Never creates invoices, payment intents or tax documents. A fiscal integration must
not consume a preview as a payable invoice without additional authorization.
"""

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from .billing import quote


def draft(db, tenant_id, *, slug, plan="community", start, end, tax_rate="0"):
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        raise ValueError("Datetime period required")
    if any(x.tzinfo is None or x.utcoffset() is None for x in (start, end)) or start >= end:
        raise ValueError("Invalid UTC-aware billing period")
    if not isinstance(slug, str) or not slug or len(slug) > 120:
        raise ValueError("Invalid tenant name")
    try:
        tax = Decimal(str(tax_rate))
    except Exception as exc:
        raise ValueError("Invalid tax rate") from exc
    if not tax.is_finite() or tax < 0 or tax > 100:
        raise ValueError("Tax rate out of range")
    result = quote(db, tenant_id, plan=plan, start=start, end=end)
    subtotal = Decimal(result["total_eur"])
    tax_amount = (subtotal * tax / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    data = {
        "document_type": "NON_FISCAL_PREVIEW",
        "billable": False,
        "tenant": slug,
        "plan": plan,
        "currency": "EUR",
        "period_start": start.astimezone(timezone.utc).isoformat(),
        "period_end": end.astimezone(timezone.utc).isoformat(),
        "lines": result["lines"],
        "subtotal_eur": str(subtotal),
        "tax_rate_percent": str(tax),
        "tax_eur": str(tax_amount),
        "total_eur": str(subtotal + tax_amount),
        "disclaimer": "Not a tax invoice. No payment or fiscal obligation is created.",
    }
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    data["sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return data


def verify(preview):
    """Verify both the canonical digest and the independently recomputed pricing.

    This is tamper detection, NOT proof of provenance or a fiscal invoice.
    """
    import hmac
    from .billing import RATE_CARDS, UNITS, DENOMINATORS

    if not isinstance(preview, dict) or set(preview) != {
        "document_type",
        "billable",
        "tenant",
        "plan",
        "currency",
        "period_start",
        "period_end",
        "lines",
        "subtotal_eur",
        "tax_rate_percent",
        "tax_eur",
        "total_eur",
        "disclaimer",
        "sha256",
    }:
        return False
    try:
        if preview["document_type"] != "NON_FISCAL_PREVIEW" or preview["billable"] is not False:
            return False
        if (
            preview["currency"] != "EUR"
            or preview["disclaimer"] != "Not a tax invoice. No payment or fiscal obligation is created."
        ):
            return False
        if not isinstance(preview["tenant"], str) or not 0 < len(preview["tenant"]) <= 120:
            return False
        plan = preview["plan"]
        if not isinstance(plan, str) or plan not in RATE_CARDS:
            return False
        begin = datetime.fromisoformat(preview["period_start"])
        end = datetime.fromisoformat(preview["period_end"])
        if any(x.tzinfo is None or x.utcoffset() is None for x in (begin, end)) or begin >= end:
            return False
        if begin.utcoffset().total_seconds() != 0 or end.utcoffset().total_seconds() != 0:
            return False
        tax = Decimal(preview["tax_rate_percent"])
        if not tax.is_finite() or not 0 <= tax <= 100 or str(tax) != preview["tax_rate_percent"]:
            return False
        lines = preview["lines"]
        if not isinstance(lines, list) or len(lines) != len(UNITS):
            return False
        subtotal = Decimal(0)
        for line, (metric, unit) in zip(lines, UNITS.items()):
            if not isinstance(line, dict) or set(line) != {"metric", "quantity", "unit", "rate_eur", "amount_eur"}:
                return False
            qty = line["quantity"]
            if line["metric"] != metric or line["unit"] != unit or type(qty) is not int or qty < 0:
                return False
            rate = Decimal(RATE_CARDS[plan][metric])
            amount = (Decimal(qty) / DENOMINATORS[metric] * rate).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
            if line["rate_eur"] != str(rate) or line["amount_eur"] != str(amount):
                return False
            subtotal += amount
        subtotal = subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        tax_amount = (subtotal * tax / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if (preview["subtotal_eur"], preview["tax_eur"], preview["total_eur"]) != (
            str(subtotal),
            str(tax_amount),
            str(subtotal + tax_amount),
        ):
            return False
        digest = preview["sha256"]
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            return False
        copied = dict(preview)
        copied.pop("sha256")
        payload = json.dumps(copied, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        return hmac.compare_digest(hashlib.sha256(payload.encode("utf-8")).hexdigest(), digest)
    except (TypeError, ValueError, OverflowError, KeyError, AttributeError, ArithmeticError):
        return False
