"""A sandbox event journal with no writes to the commercial or usage ledgers."""

from dataclasses import asdict, dataclass, replace
import json
import secrets
from typing import Literal

from fastapi import Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from . import sandbox_provider as provider
from .audit import append_in_business_transaction
from .db import RetiredTenant, SandboxEvent, Tenant, User
from .reservations import lock_tenant

PRICES = {"starter": 1000, "team": 4900}
EVENTS = {
    "start": "subscription.started",
    "renew": "subscription.renewed",
    "fail": "subscription.failed",
    "cancel": "subscription.cancelled",
    "refund": "refund",
    "invoice_accept": "invoice.accepted",
    "invoice_reject": "invoice.rejected",
}
ACTIONS = {value: key for key, value in EVENTS.items()}
ROOT = "/api/admin/sandbox/{tenant}"
SUBSCRIPTIONS = ROOT + "/subscriptions"
FLAGS = {"mode": "sandbox", "document_type": "NON_FISCAL", "fiscal": False, "verified_payment": False}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")


class Start(Command):
    plan: Literal["starter", "team"]


class Simulate(Command):
    action: Literal["renew", "fail", "cancel", "refund", "invoice_accept", "invoice_reject"]


@dataclass(frozen=True)
class Snapshot:
    status: str
    cycles: int
    paid_cents: int
    invoice_status: str


def _amount(action, plan):
    return PRICES[plan] if action in ("start", "renew", "refund", "invoice_accept", "invoice_reject") else 0


def _apply(previous, action, price):
    if previous is None and action == "start":
        return Snapshot("active", 1, price, "pending")
    if previous and previous.status in ("active", "past_due"):
        if action == "renew":
            return Snapshot("active", previous.cycles + 1, previous.paid_cents + price, "pending")
        if action == "fail":
            return replace(previous, status="past_due")
        if action == "cancel":
            return replace(previous, status="cancelled")
    if previous and previous.status != "refunded" and previous.paid_cents >= price:
        if action == "refund":
            return replace(previous, status="refunded", paid_cents=previous.paid_cents - price)
        if previous.invoice_status in ("pending", "rejected") and action in ("invoice_accept", "invoice_reject"):
            return replace(previous, invoice_status="accepted" if action == "invoice_accept" else "rejected")
    raise HTTPException(409, "Invalid sandbox transition")


def _scope(db, slug, write=False):
    if write and db.bind.dialect.name == "sqlite":
        db.execute(text("UPDATE sandbox_events SET sequence=sequence WHERE 0"))
    tenant = db.scalar(select(Tenant).filter_by(slug=slug))
    if tenant is None:
        raise HTTPException(404, "Unknown tenant")
    if write:
        lock_tenant(db, tenant.id)
    if db.get(RetiredTenant, tenant.id):
        raise HTTPException(404, "Unknown tenant")
    return tenant


def _latest(db, tenant, subscription_id):
    return db.scalar(
        select(SandboxEvent)
        .filter_by(tenant_id=tenant.id, subscription_id=subscription_id)
        .order_by(SandboxEvent.sequence.desc())
        .limit(1)
    )


def _retry(db, tenant, reference):
    return db.scalar(select(SandboxEvent).filter_by(tenant_id=tenant.id, request_id=reference))


def _snapshot(row):
    return Snapshot(row.status, row.cycles, row.paid_cents, row.invoice_status) if row else None


def _receive(db, secret, body, signature, actor=None):
    try:
        event = provider.verify(secret, body, signature)
    except provider.SandboxError:
        raise HTTPException(401, "Invalid sandbox delivery") from None
    tenant = _scope(db, event["tenant_id"], True)
    sid = event["subscription_id"]
    result = {**FLAGS, "id": sid, "event_id": event["id"]}
    duplicate = _retry(db, tenant, event["reference"])
    if duplicate is not None:
        if duplicate.payload != body.decode("ascii"):
            raise HTTPException(409, "Sandbox request ID conflict")
        # Release the SQLite writer before the independent middleware audit.
        db.rollback()
        return {**result, "duplicate": True}
    previous = _latest(db, tenant, sid)
    if event["sequence"] != (previous.sequence + 1 if previous else 1):
        raise HTTPException(409, "Out-of-order sandbox event")
    if previous and json.loads(previous.payload)["plan"] != event["plan"]:
        raise HTTPException(409, "Incorrect plan")
    action = ACTIONS[event["kind"]]
    if event["currency"] != "EUR" or event["amount_minor"] != _amount(action, event["plan"]):
        raise HTTPException(409, "Incorrect simulated amount")
    snapshot = _apply(_snapshot(previous), action, PRICES[event["plan"]])
    db.add(
        SandboxEvent(
            tenant_id=tenant.id,
            event_key=event["id"],
            subscription_id=sid,
            request_id=event["reference"],
            sequence=event["sequence"],
            payload=body.decode("ascii"),
            **asdict(snapshot),
        )
    )
    append_in_business_transaction(
        db,
        actor_id=actor,
        tenant_id=tenant.id,
        action="sandbox." + action,
        method="POST",
        resource="sandbox/" + event["id"],
        status_code=200,
    )
    db.commit()
    return {**result, "duplicate": False}


def _statement(db, tenant):
    rows = db.scalars(select(SandboxEvent).filter_by(tenant_id=tenant.id).order_by(SandboxEvent.id))
    subscriptions, events = {}, []
    reconciled = True
    for row in rows:
        try:
            event = json.loads(row.payload)
            sid, plan, action = row.subscription_id, event["plan"], ACTIONS[event["kind"]]
            prior, old_plan, count = subscriptions.get(sid, (None, plan, 0))
            current = _apply(prior, action, PRICES[plan])
            # Rebuild the canonical payload from the persisted identifiers and independent price list.
            expected = provider.canonical_body(
                currency="EUR",
                kind=EVENTS[action],
                tenant_id=tenant.slug,
                subscription_id=sid,
                reference=row.request_id,
                plan=plan,
                amount_minor=_amount(action, plan),
                sequence=count + 1,
            )
            if (
                current != _snapshot(row)
                or expected != row.payload.encode()
                or event["id"] != row.event_key
                or plan != old_plan
                or row.sequence != count + 1
            ):
                reconciled = False
            subscriptions[sid] = (current, plan, count + 1)
            events.append(
                {
                    "id": row.event_key,
                    "subscription_id": sid,
                    "action": action,
                    "status": current.status,
                    "amount_cents": event["amount_minor"],
                    "sequence": count + 1,
                    "received_at": row.received_at,
                }
            )
        except (ValueError, KeyError, TypeError, HTTPException, RecursionError):
            reconciled = False
    return {
        **FLAGS,
        "reconciled": reconciled,
        "subscriptions": [
            {
                "id": sid,
                "plan": plan,
                "amount_cents": PRICES[plan],
                "currency": "EUR",
                "sequence": count,
                **asdict(state),
            }
            for sid, (state, plan, count) in subscriptions.items()
        ],
        "events": events,
    }


def install_sandbox(app, db_dep, current_user, require_admin, settings):
    local_key = secrets.token_bytes(32)

    @app.get(ROOT)
    def statement(tenant: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        return _statement(db, _scope(db, tenant))

    @app.get(SUBSCRIPTIONS + "/{subscription_id}/invoice")
    def preview(tenant: str, subscription_id: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        report = _statement(db, _scope(db, tenant))
        if not report["reconciled"]:
            raise HTTPException(409, "Review sandbox discrepancies first")
        for sub in report["subscriptions"]:
            if sub["id"] == subscription_id:
                return {
                    **FLAGS,
                    "tenant": tenant,
                    "subscription_id": subscription_id,
                    "reference": f"SBX-{subscription_id}-{sub['cycles']}",
                    "cycle": sub["cycles"],
                    "plan": sub["plan"],
                    "currency": sub["currency"],
                    "amount_cents": sub["amount_cents"],
                    "invoice_status": sub["invoice_status"],
                    "refunded": sub["status"] == "refunded",
                }
        raise HTTPException(404, "Unknown sandbox subscription")

    def submit(db, user, tenant, command, sid=None):
        require_admin(user)
        target = _scope(db, tenant, True)
        retry = _retry(db, target, command.request_id)
        if sid is None:
            action, plan = "start", command.plan
            sid = retry.subscription_id if retry else secrets.token_hex(16)
            sequence = 1
        else:
            previous = _latest(db, target, sid)
            if not previous:
                raise HTTPException(404, "Unknown sandbox subscription")
            action, plan = command.action, json.loads(previous.payload)["plan"]
            sequence = retry.sequence if retry else previous.sequence + 1
        body, signature = provider.issue(
            local_key,
            kind=EVENTS[action],
            tenant_id=tenant,
            subscription_id=sid,
            reference=command.request_id,
            plan=plan,
            amount_minor=_amount(action, plan),
            sequence=sequence,
        )
        return _receive(db, local_key, body, signature, user.id)

    @app.post(SUBSCRIPTIONS)
    def start(tenant: str, data: Start, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        return submit(db, user, tenant, data)

    @app.post(SUBSCRIPTIONS + "/{subscription_id}/simulate")
    def simulate(
        tenant: str,
        subscription_id: str,
        data: Simulate,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        return submit(db, user, tenant, data, subscription_id)

    @app.post("/api/sandbox/webhook")
    async def webhook(request: Request, db: Session = Depends(db_dep)):
        secret = settings.sandbox_webhook_secret
        if not secret.strip() or len(secret.encode()) < 32 or secret == settings.jwt_secret:
            raise HTTPException(404, "Sandbox callback disabled")
        buf = bytearray()
        async for part in request.stream():
            if len(buf) + len(part) > provider.MAX_BODY_BYTES:
                raise HTTPException(413, "Sandbox callback too large")
            buf.extend(part)
        return await run_in_threadpool(
            _receive, db, secret, bytes(buf), request.headers.get("X-PackSphere-Signature", "")
        )
