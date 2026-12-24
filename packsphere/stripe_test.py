"""Opt-in Stripe test checkout. No live credentials, card data, or entitlement mutations."""

import hashlib
import hmac
from http.client import HTTPSConnection
import json
import re
import time
from typing import Literal
from urllib.parse import urlencode, urlsplit

from fastapi import Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import Column, Integer, MetaData, String, Table, select, update
from sqlalchemy.orm import Session

from .audit import append_in_business_transaction
from .commercial_sandbox import _scope
from .db import ServerOption, User, Tenant

OPTION = "paid_mode_enabled"
ROOT = "/api/admin/stripe/{slug}"
SWITCH = "/api/admin/settings/payments"
metadata = MetaData()
sessions = Table(
    "stripe_test_sessions",
    metadata,
    Column("tenant", Integer, primary_key=True),
    Column("reference", String(64), nullable=False, unique=True),
    Column("session", String(150), unique=True),
    Column("subscription", String(150), unique=True),
    Column("plan", String(24), nullable=False),
    Column("price", String(150), nullable=False),
    Column("state", String(32), nullable=False),
    Column("created", Integer, nullable=False),
)
events = Table(
    "stripe_test_deliveries",
    metadata,
    Column("event", String(150), primary_key=True),
    Column("digest", String(64), nullable=False),
)
MAX_BODY = 512 * 1024


class Toggle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


class Checkout(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Literal["starter", "team"]
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")


def configured(settings):
    origin = urlsplit(settings.public_base_url)
    return bool(
        re.fullmatch(r"(?:sk|rk)_test_[A-Za-z0-9]{16,}", settings.stripe_test_key)
        and re.fullmatch(r"whsec_[A-Za-z0-9]{16,}", settings.stripe_webhook_secret)
        and all(
            re.fullmatch(r"price_[a-zA-Z0-9]{5,120}", x)
            for x in (settings.stripe_starter_price, settings.stripe_team_price)
        )
        and settings.stripe_starter_price != settings.stripe_team_price
        and origin.scheme == "https"
        and origin.hostname
        and not (origin.username or origin.password or origin.query or origin.fragment)
    )


def enabled(db, settings):
    value = db.get(ServerOption, OPTION)
    return bool(value and value.value == 1 and configured(settings))


def check(result):
    if not result:
        raise HTTPException(409, "Unexpected Stripe test state")


def stripe(settings, path, fields=None, identity=None):
    if not configured(settings):
        raise HTTPException(503, "Stripe test configuration required")
    conn = HTTPSConnection("api.stripe.com", timeout=8)
    try:
        headers = {"Authorization": "Bearer " + settings.stripe_test_key}
        if identity:
            headers["Idempotency-Key"] = identity
        if fields is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        conn.request(
            "GET" if fields is None else "POST", "/v1/" + path, None if fields is None else urlencode(fields), headers
        )
        response = conn.getresponse()
        data = response.read(MAX_BODY + 1)
        if response.status != 200 or len(data) > MAX_BODY:
            raise ValueError
        result = json.loads(data)
        if not isinstance(result, dict) or result.get("livemode") is not False:
            raise ValueError
        return result
    except Exception:
        raise HTTPException(502, "Stripe test service unavailable") from None
    finally:
        conn.close()


def verify(raw, header, secret):
    if not secret or len(raw) > MAX_BODY or len(header) > 4096:
        raise HTTPException(401, "Invalid Stripe delivery")
    parts = [s.strip().partition("=") for s in header.split(",")]
    times = [v for k, _, v in parts if k == "t"]
    if len(times) == 1 and re.fullmatch("[0-9]{1,12}", times[0]) and abs(time.time() - int(times[0])) <= 300:
        expected = hmac.digest(secret.encode(), times[0].encode() + b"." + raw, "sha256").hex()
        if any(k == "v1" and re.fullmatch("[a-f0-9]{64}", v) and hmac.compare_digest(expected, v) for k, _, v in parts):
            try:
                event = json.loads(raw)
                if (
                    event["livemode"] is False
                    and re.fullmatch("evt_[a-zA-Z0-9]{1,135}", event["id"])
                    and isinstance(event["type"], str)
                    and isinstance(event["data"]["object"], dict)
                ):
                    return event
            except (TypeError, KeyError, ValueError, RecursionError):
                pass
    raise HTTPException(401, "Invalid Stripe delivery")


def reconcile(db, settings, row):
    # Re-read provider state, including after delayed or out-of-order webhooks.
    remote = stripe(settings, "checkout/sessions/" + row.session + "?expand%5B%5D=subscription")
    check(
        remote.get("id") == row.session
        and remote.get("mode") == "subscription"
        and remote.get("client_reference_id") == row.reference
    )
    state = remote.get("status")
    subscription = None
    if state == "complete":
        sub = remote.get("subscription")
        check(
            isinstance(sub, dict)
            and sub.get("livemode") is False
            and sub.get("customer") == remote.get("customer")
            and sub.get("customer")
        )
        subscription = sub.get("id")
        check(
            isinstance(subscription, str)
            and re.fullmatch("sub_[a-zA-Z0-9]{1,135}", subscription)
            and row.subscription in (None, subscription)
        )
        items = (sub.get("items") or {}).get("data", [])
        check(len(items) == 1 and items[0]["price"]["id"] == row.price and items[0].get("quantity") == 1)
        state = sub.get("status")
        check(
            state
            in {"active", "trialing", "incomplete", "incomplete_expired", "past_due", "unpaid", "paused", "canceled"}
        )
    else:
        check(state in {"open", "expired"} and not row.subscription)
    db.execute(
        update(sessions).where(sessions.c.reference == row.reference).values(state=state, subscription=subscription)
    )
    return {"mode": "test", "state": state, "plan": row.plan}


def record(db, tenant, actor, action):
    append_in_business_transaction(
        db,
        actor_id=actor,
        tenant_id=tenant,
        action="stripe.test." + action,
        resource="/api/admin/stripe",
        method="POST",
        status_code=200,
    )
    db.commit()


def install(app, db_dep, current_user, require_admin, settings):
    def require_test(db):
        if not enabled(db, settings):
            raise HTTPException(403, "Payments disabled")

    @app.get(SWITCH)
    def status(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        return dict(enabled=enabled(db, settings), configured=configured(settings), mode="test")

    @app.patch(SWITCH)
    def toggle(data: Toggle, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        if data.enabled and not configured(settings):
            raise HTTPException(409, "Configure Stripe test credentials and prices first")
        db.merge(ServerOption(key=OPTION, value=int(data.enabled)))
        append_in_business_transaction(
            db,
            actor_id=user.id,
            action="payments.enable" if data.enabled else "payments.disable",
            resource=SWITCH,
            method="PATCH",
            status_code=200,
        )
        db.commit()
        return status(user, db)

    @app.post(ROOT + "/checkout")
    def checkout(slug: str, data: Checkout, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        require_test(db)
        tenant = _scope(db, slug, True)
        price = settings.stripe_starter_price if data.plan == "starter" else settings.stripe_team_price
        ref = hashlib.sha256(f"{tenant.id}:{data.request_id}".encode()).hexdigest()
        row = db.execute(select(sessions).where(sessions.c.tenant == tenant.id)).first()
        if row and row.reference != ref and row.state in {"expired", "canceled", "incomplete_expired"}:
            db.execute(sessions.delete().where(sessions.c.tenant == tenant.id))
            row = None
        if not row:
            db.execute(
                sessions.insert().values(
                    tenant=tenant.id,
                    reference=ref,
                    plan=data.plan,
                    price=price,
                    state="starting",
                    created=int(time.time()),
                )
            )
            record(db, tenant.id, user.id, "start")
            tenant = _scope(db, slug, True)
            row = db.execute(select(sessions).where(sessions.c.tenant == tenant.id)).one()
        check(
            row.reference == ref and row.price == price and row.plan == data.plan and row.state in {"starting", "open"}
        )
        require_test(db)
        if row.session:
            result = stripe(settings, "checkout/sessions/" + row.session)
        else:
            check(time.time() - row.created < 23 * 3600)
            home = settings.public_base_url.rstrip("/") + "/"
            result = stripe(
                settings,
                "checkout/sessions",
                {
                    "mode": "subscription",
                    "line_items[0][price]": price,
                    "line_items[0][quantity]": 1,
                    "client_reference_id": ref,
                    "subscription_data[metadata][packsphere]": ref,
                    "success_url": home + "#billing",
                    "cancel_url": home + "#billing",
                },
                ref,
            )
        sid = result.get("id")
        check(
            isinstance(sid, str)
            and re.fullmatch("cs_test_[a-zA-Z0-9]{1,135}", sid)
            and result.get("client_reference_id") == ref
            and result.get("status") == "open"
            and result.get("mode") == "subscription"
            and row.session in (None, sid)
        )
        url = result.get("url")
        check(isinstance(url, str) and url.startswith("https://checkout.stripe.com/"))
        db.execute(update(sessions).where(sessions.c.reference == ref).values(session=sid, state="open"))
        record(db, tenant.id, user.id, "checkout")
        return {"mode": "test", "url": url}

    @app.post(ROOT + "/reconcile")
    def sync(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        require_test(db)
        tenant = _scope(db, slug, True)
        row = db.execute(select(sessions).where(sessions.c.tenant == tenant.id)).first()
        if not row or not row.session:
            raise HTTPException(404, "No checkout")
        result = reconcile(db, settings, row)
        record(db, tenant.id, user.id, "reconcile")
        return result

    def deliver(db, raw, signature):
        require_test(db)
        event = verify(raw, signature, settings.stripe_webhook_secret)
        obj = event["data"]["object"]
        kind = event["type"]
        if kind in {"checkout.session.completed", "checkout.session.expired"}:
            selector = sessions.c.session
        elif kind in {
            "customer.subscription.updated",
            "customer.subscription.deleted",
            "customer.subscription.created",
        }:
            selector = sessions.c.subscription
        else:
            return {"ignored": True}
        ident = obj.get("id")
        check(isinstance(ident, str) and bool(ident))
        slug = db.scalar(select(Tenant.slug).join(sessions, Tenant.id == sessions.c.tenant).where(selector == ident))
        if not slug:
            return {"ignored": True}
        tenant = _scope(db, slug, True)
        digest = hashlib.sha256(raw).hexdigest()
        prior = db.scalar(select(events.c.digest).where(events.c.event == event["id"]))
        if prior:
            check(prior == digest)
            return {"duplicate": True}
        row = db.execute(select(sessions).where(sessions.c.tenant == tenant.id, selector == ident)).one()
        result = reconcile(db, settings, row)
        db.execute(events.insert().values(event=event["id"], digest=digest))
        record(db, tenant.id, None, "delivery")
        return result

    @app.post("/api/stripe/webhook")
    async def webhook(request: Request, db: Session = Depends(db_dep)):
        body = bytearray()
        async for part in request.stream():
            if len(body) + len(part) > MAX_BODY:
                raise HTTPException(413, "Delivery too large")
            body.extend(part)
        return await run_in_threadpool(deliver, db, bytes(body), request.headers.get("stripe-signature", ""))
