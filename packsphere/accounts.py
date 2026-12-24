"""Access transitions. Historical foreign keys survive account removal."""

import json
import secrets
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from .audit import append_in_business_transaction
from .db import AccountState, ApiCredential, DavCredential, Membership, RetiredTenant, Tenant, User
from .reservations import lock_tenant, lock_user


class Activation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: StrictBool


class ChangeRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["owner", "maintainer", "publisher", "reader"]


class Quota(BaseModel):
    quota_bytes: int | None = Field(strict=True, ge=0, le=2**63 - 1)


def enabled(db, uid, claims=None):
    state = db.get(AccountState, uid, populate_existing=True)
    if state is not None and (not state.active or state.deleted):
        return False
    return claims is None or claims.get("epoch", 0) == (state.epoch if state else 0)


def epoch(db, uid):
    row = db.get(AccountState, uid)
    return row.epoch if row else 0


def account_fields(state):
    return {"active": state.active if state else True, "deleted": state.deleted if state else False}


def identity_lock(db):
    # Serialize ownership transfers even if two different users change concurrently.
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(78345723)"))
    elif db.bind.dialect.name == "sqlite":
        db.execute(text("UPDATE account_states SET epoch=epoch WHERE 0"))


def revoke(db, uid, *, credentials=False, tenant=None):
    identity_lock(db)
    lock_user(db, uid)
    state = db.get(AccountState, uid, populate_existing=True)
    if state is None:
        state = AccountState(user_id=uid, epoch=0, active=True, deleted=False)
        db.add(state)
    state.epoch += 1
    if credentials:
        stmt = update(ApiCredential).where(ApiCredential.creator_id == uid)
        if tenant:
            stmt = stmt.where(ApiCredential.tenant_id == tenant.id)
        db.execute(stmt.values(revoked=True))
        for token in db.scalars(
            select(DavCredential).where(DavCredential.user_id == uid, DavCredential.revoked.is_(False))
        ):
            if tenant is None or tenant.slug in json.loads(token.tenants):
                token.revoked = True
    db.flush()
    return state


def transfer(db, tenant, uid):
    other = db.scalars(
        select(Membership.user_id)
        .outerjoin(AccountState, AccountState.user_id == Membership.user_id)
        .where(
            Membership.tenant_id == tenant.id,
            Membership.role == "owner",
            Membership.user_id != uid,
            (AccountState.user_id.is_(None)) | (AccountState.active.is_(True) & AccountState.deleted.is_(False)),
        )
        .order_by(Membership.user_id)
    ).first()
    if other is None:
        raise HTTPException(409, "Assign another active owner first")
    if tenant.owner_id == uid:
        tenant.owner_id = other


def install_accounts(app, db_dep, current_user, access, require_admin):
    def commit(db, user, action, resource, method, tenant=None):
        append_in_business_transaction(
            db,
            actor_id=user.id,
            tenant_id=tenant.id if tenant else None,
            action=action,
            resource=resource,
            method=method,
            status_code=200,
        )
        db.commit()

    @app.post("/api/me/logout")
    def logout(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        revoke(db, user.id)
        commit(db, user, "account.logout", "/api/me/logout", "POST")
        return {"revoked": True}

    @app.post("/api/admin/users/{user_id}/revoke-sessions")
    def revoke_sessions(user_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        if not db.get(User, user_id):
            raise HTTPException(404, "User not found")
        revoke(db, user_id)
        commit(db, user, "admin.sessions.revoke", f"/api/admin/users/{user_id}/revoke-sessions", "POST")
        return {"revoked": True}

    def change(db, user, uid, active, delete):
        require_admin(user)
        identity_lock(db)
        if uid == user.id:
            raise HTTPException(409, "Cannot deactivate or remove your own administrator account")
        target = db.get(User, uid)
        if not target:
            raise HTTPException(404, "User not found")
        old = db.get(AccountState, uid)
        if old and old.deleted:
            raise HTTPException(410, "Account removed")
        state = revoke(db, uid, credentials=not active)
        if not active and state.active:
            for tenant in db.scalars(
                select(Tenant)
                .where(Tenant.owner_id == uid, ~Tenant.id.in_(select(RetiredTenant.tenant_id)))
                .order_by(Tenant.id)
            ):
                lock_tenant(db, tenant.id)
                transfer(db, tenant, uid)
        state.active = active
        if delete:
            for row in db.scalars(select(Membership).where(Membership.user_id == uid)):
                db.delete(row)
            target.username = "removed-" + secrets.token_hex(16)
            target.password_hash = secrets.token_hex(48)  # Deliberately invalid Argon2 encoding.
            target.is_admin = False
            state.deleted = True
        action = "remove" if delete else "enable" if active else "disable"
        commit(db, user, "admin.user." + action, f"/api/admin/users/{uid}", "DELETE" if delete else "PATCH")
        return {"id": uid, **account_fields(state)}

    @app.patch("/api/admin/users/{user_id}")
    def activate(user_id: int, data: Activation, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        return change(db, user, user_id, data.active, False)

    @app.delete("/api/admin/users/{user_id}")
    def remove(user_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        return change(db, user, user_id, False, True)

    def membership(db, user, slug, uid, role):
        identity_lock(db)
        tenant = access(db, slug, user)
        if not user.is_admin and not db.scalar(
            select(Membership.id).where(
                Membership.tenant_id == tenant.id, Membership.user_id == user.id, Membership.role == "owner"
            )
        ):
            raise HTTPException(403, "Owner required")
        row = db.scalar(select(Membership).where(Membership.tenant_id == tenant.id, Membership.user_id == uid))
        if not row:
            raise HTTPException(404, "Membership not found")
        if role and not enabled(db, uid):
            raise HTTPException(409, "Inactive account")
        if row.role == role:
            return {"user_id": uid, "role": role}
        revoke(db, uid, credentials=True, tenant=tenant)
        lock_tenant(db, tenant.id)
        if row.role == "owner":
            transfer(db, tenant, uid)
        if role:
            row.role = role
        else:
            db.delete(row)
        commit(
            db,
            user,
            "tenant.member.update" if role else "tenant.member.remove",
            f"/api/tenants/{slug}/members/{uid}",
            "PATCH" if role else "DELETE",
            tenant,
        )
        return {"user_id": uid, "role": role}

    @app.patch("/api/tenants/{slug}/members/{user_id}")
    def change_member(
        slug: str, user_id: int, data: ChangeRole, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        return membership(db, user, slug, user_id, data.role)

    @app.delete("/api/tenants/{slug}/members/{user_id}")
    def remove_member(slug: str, user_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        return membership(db, user, slug, user_id, None)

    @app.patch("/api/tenants/{slug}/quota")
    def change_quota(slug: str, data: Quota, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        tenant = access(db, slug, user)
        lock_tenant(db, tenant.id)
        tenant.quota_bytes = data.quota_bytes
        commit(db, user, "admin.tenant.quota", f"/api/tenants/{slug}/quota", "PATCH", tenant)
        return {"slug": slug, "quota_bytes": tenant.quota_bytes}
