import uuid
from contextvars import ContextVar
import hashlib
import json
import base64
import jwt
import os
import re
import secrets
import hmac
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, Header, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import VERSION, REVISION, CREATOR, RELEASE_CHANNEL
from .config import Settings
from .db import (
    Base,
    RetiredTenant,
    AccountState,
    SFTPMount,
    User,
    Tenant,
    Membership,
    Artifact,
    ApiCredential,
    LedgerEvent,
    OutboxEvent,
    DavCredential,
    BackupRecord,
    ServerOption,
    GlobalJob,
    make_engine,
    session_factory,
)
from . import audit as audit_service
from . import accounts
from . import stripe_test, fatturapa
from .commercial_sandbox import install_sandbox
from .operations import immediate, install_operations
from .file_lifecycle import account_artifact_upload, install_file_lifecycle
from .mirror import (
    load_config as load_mirror_config,
    mirror_status,
    MirrorError,
    safe_path as safe_mirror_path,
    verify_snapshot as verify_mirror_snapshot,
)
from .jobqueue import enqueue_in_transaction
from .publication_journal import begin as begin_publication, change_state as publication_state
from .security import passwords, encode_token, decode_token
from .oci import public_pull_allowed, router as oci_router
from .github_oidc import verify_github_token, authorized_claims
from .repositories import publish, resolve, PublishError, SAFE, rollback, resolve_generation
from .billing import quote, RATE_CARDS
from .publish_metering import PublishMeter
from .download_metering import DownloadMetering, download_response, ledger_meter
from .storage_accounting import storage_breakdown, upload_events
from .reservations import lock_user, lock_tenant, reserve, transition, ReservationError
from .oci_publication import publish_blob
from .usage_metering import record as meter_usage
from .invoice_drafts import draft as billing_draft
from .billing_draft_store import (
    create as save_billing_draft,
    list_drafts as list_billing_drafts,
    get_draft as get_billing_draft,
)
from .storage import make_store, StorageError
from .webdav import install_dav
from .backups import create_backup, cleanup as cleanup_backups, read_file, delete_file, write_file, NAME
from contextlib import ExitStack, contextmanager


def _verify_password(stored, supplied):
    try:
        return passwords.verify(stored, supplied)
    except Exception:
        return False


SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


class Login(BaseModel):
    username: str
    password: str


class TenantNew(BaseModel):
    slug: str
    quota_bytes: int | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class Registration(BaseModel):
    username: str
    password: str


class PublishRequest(BaseModel):
    kind: str
    project: str
    channel: str = "stable"
    distribution: str
    artifact_names: list[str]
    gpg_fingerprint: str | None = None


class DavTokenNew(BaseModel):
    protocol: str = "dav"
    label: str = "Remote mount"
    lifetime_minutes: int = 1440
    tenants: list[str] = []
    projects: list[str] = []


class CredentialNew(BaseModel):
    label: str
    scope: str = "publish"
    lifetime_minutes: int = 60


class MembershipNew(BaseModel):
    username: str
    role: str = "reader"


def account_repository_publish(db: Session, tenant_id: int, result: dict):
    """PublishMeter commits this pair and removes the durable intent atomically."""
    generation = result["generation"]
    meter_usage(db, tenant_id, f"repository-publish:{tenant_id}:{generation}", "publish_jobs", 1)


def create_app(settings=None):
    from .readiness import Readiness

    settings = settings or Settings()
    if len(settings.jwt_secret) < 32:
        raise RuntimeError("PACKSPHERE_JWT_SECRET must contain at least 32 characters")
    engine = make_engine(settings)
    SessionLocal = session_factory(engine)
    store = Path(settings.storage_root).resolve()
    recovery_fence_resource = os.environ.get("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE")
    if recovery_fence_resource is not None:
        from .writer_fencing import writer_lock_key

        writer_lock_key(recovery_fence_resource)
        if engine.dialect.name != "postgresql":
            raise RuntimeError("Recovery writer fencing requires PostgreSQL")
    recovery_fence_kwargs = (
        {"fencing_engine": engine, "fencing_resource": recovery_fence_resource}
        if recovery_fence_resource is not None
        else {}
    )
    # The two upload routes hold one fence across staging, the journal commit,
    # storage publication, metadata commit and cleanup. Avoid nesting a second
    # pool checkout in the store while writers are waiting for DB connections.
    artifact_store = make_store(settings)

    @contextmanager
    def artifact_writer(db):
        from .writer_fencing import coordinated_writer_lock, WriterFenceBusy

        if recovery_fence_resource is None:
            yield lambda: None
            return
        try:
            with coordinated_writer_lock(engine, recovery_fence_resource) as verify:
                try:
                    yield verify
                except BaseException:
                    db.rollback()
                    raise
        except WriterFenceBusy as exc:
            raise HTTPException(503, "Artifact publication unavailable during recovery") from exc

    def admit_artifact(db, tenant_id, uploader_id, name, sha, size):
        """Keep user and tenant locks from admission through storage and metadata commit."""
        publication_id = None
        if settings.storage_backend.lower() in ("local", "posix", "nfs", "cephfs"):
            intent = begin_publication(db, tenant_id, "artifact:" + uuid.uuid4().hex, sha, size)
            publication_id = intent.id
            db.commit()  # Never persist an admitted reservation across this lock boundary.
        try:
            if size:
                reservation = reserve(
                    db, tenant_id, uploader_id, size, "file-upload:" + uuid.uuid4().hex, storage_root=store
                )
            else:
                # The CI route supports zero-byte artifacts.
                lock_user(db, uploader_id)
                lock_tenant(db, tenant_id)
                reservation = None
            if db.get(RetiredTenant, tenant_id) or not accounts.enabled(db, uploader_id):
                raise HTTPException(403, "Upload no longer authorized")
            if db.scalar(select(Artifact.id).where(Artifact.tenant_id == tenant_id, Artifact.name == name)):
                raise HTTPException(409, "Artifact already exists")
        except (ReservationError, HTTPException) as exc:
            db.rollback()
            if publication_id:
                publication_state(db, tenant_id, publication_id, "failed")
                db.commit()
            if isinstance(exc, ReservationError):
                raise HTTPException(413, str(exc)) from exc
            raise
        return publication_id, reservation

    @asynccontextmanager
    async def lifespan(app):
        store.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(engine)
        if stripe_test.configured(settings):
            stripe_test.metadata.create_all(engine)
        with SessionLocal.begin() as db:
            if settings.bootstrap_password and not db.scalar(select(User.id).limit(1)):
                user = User(
                    username=settings.bootstrap_user,
                    password_hash=passwords.hash(settings.bootstrap_password),
                    is_admin=True,
                    quota_bytes=None,
                )
                db.add(user)
                db.flush()
                tenant = Tenant(slug="default", owner_id=user.id, quota_bytes=None)
                db.add(tenant)
                db.flush()
                db.add(Membership(tenant_id=tenant.id, user_id=user.id, role="owner"))
        yield
        engine.dispose()

    def limits(db):
        defaults = {
            "max_upload_bytes": settings.max_upload_bytes,
            "max_concurrent_jobs": settings.max_concurrent_jobs,
            "default_user_quota_bytes": settings.default_user_quota_bytes,
        }
        return {k: (row.value if (row := db.get(ServerOption, k)) else v) for k, v in defaults.items()}

    app = FastAPI(title="PackSphere", version=f"{VERSION}-r{REVISION}", lifespan=lifespan)

    if settings.registry_backend == "s3":
        from .registry_store import Registry, RegistryMiddleware
        app.add_middleware(RegistryMiddleware,registry=Registry(engine,store,artifact_store))
    elif settings.registry_backend != "posix":
        raise RuntimeError("Unknown registry backend")
    audit_actor = ContextVar("packsphere_actor", default=None)

    def authenticated(uid):
        state = audit_actor.get()
        if state is not None:
            state.verified_actor = uid
        return uid

    # Record administrative mutations and authentication failures. Never record bodies,
    # query strings, tokens or credentials. Route templates hide user-supplied IDs.
    @app.middleware("http")
    async def audit_requests(request: Request, call_next):
        route_path = request.url.path
        selected = (
            request.method not in ("GET", "HEAD", "OPTIONS") and route_path.startswith(("/api/", "/v2/"))
        ) or route_path == "/api/login"
        selected = selected or (
            route_path.startswith("/api/admin/")
            and request.method == "GET"
            and not route_path.startswith("/api/admin/audit")
        )
        status = 500
        # Reserve eight characters for ":outcome" in audit_records.request_id VARCHAR(36).
        audit_request_id = secrets.token_hex(14)
        # Write a durable security intent before high-risk mutation dispatch.
        # Reject the operation if the audit database is unavailable.
        if audit_service.requires_durable_preflight(request.method, route_path):
            from fastapi.responses import JSONResponse

            def write_intent():
                with SessionLocal() as audit_db:
                    audit_service.durable_preflight(
                        audit_db,
                        method=request.method,
                        resource=audit_service.preflight_resource(route_path),
                        request_id=audit_request_id + ":intent",
                    )

            try:
                await run_in_threadpool(write_intent)
            except Exception:
                import logging

                logging.getLogger("packsphere.audit").exception("Security audit preflight failed")
                return JSONResponse(status_code=503, content={"detail": "Security audit unavailable"})
        state = request.state
        marker = audit_actor.set(state)
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            audit_actor.reset(marker)
            if selected:
                def write_outcome():
                    actor_id = None
                    tenant_id = None
                    auth = request.headers.get("authorization", "")
                    if auth.startswith("Bearer "):
                        try:
                            actor_id = int(decode_token(settings.jwt_secret, auth[7:])["sub"])
                        except (jwt.PyJWTError, KeyError, TypeError, ValueError, OverflowError):
                            # Unauthenticated or malformed tokens have no attributable actor.
                            actor_id = None
                    route = request.scope.get("route")
                    safe_path = getattr(route, "path", None) or route_path
                    if safe_path == route_path:
                        # Unknown URL can contain secrets: retain only a coarse route class.
                        safe_path = (
                            "/api/tenants"
                            if route_path == "/api/tenants"
                            else "/api/tenants/{slug}"
                            if route_path.startswith("/api/tenants/")
                            else "/api/login"
                            if route_path == "/api/login"
                            else "/api/admin/<resource>"
                            if route_path.startswith("/api/admin/")
                            else "/api/<unmatched>"
                        )
                    with SessionLocal() as session:
                        if actor_id and not session.get(User, actor_id):
                            actor_id = None
                        slug = request.path_params.get("slug") if request.path_params else None
                        actor_id = getattr(state, "verified_actor", actor_id)
                        if slug:
                            tenant = session.scalar(select(Tenant.id).where(Tenant.slug == slug))
                            tenant_id = tenant
                        audit_service.event(
                            session,
                            actor_id=actor_id,
                            tenant_id=tenant_id,
                            action=(
                                "auth.login"
                                if route_path == "/api/login"
                                else ("oci." if safe_path.startswith("/v2/") else "admin." if safe_path.startswith("/api/admin/") else "api.")
                                + request.method.lower()
                            ),
                            resource=safe_path,
                            method=request.method,
                            status_code=status,
                            ip_address=request.client.host if request.client else None,
                            request_id=audit_request_id + ":outcome",
                        )

                try:
                    await run_in_threadpool(write_outcome)
                except Exception:
                    # Audit failures must not expose secrets; production should alert
                    # and reject security-sensitive mutations via a dedicated policy.
                    import logging

                    logging.getLogger("packsphere.audit").exception("Audit append failed")

    @app.get("/", response_class=HTMLResponse)
    def dashboard():
        return (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")

    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

    def db_dep():
        with SessionLocal() as db:
            yield db

    def current_user(authorization: str | None = Header(default=None), db: Session = Depends(db_dep)):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Bearer token required")
        try:
            payload = decode_token(settings.jwt_secret, authorization[7:])
            user = db.get(User, int(payload["sub"]))
        except Exception:
            raise HTTPException(401, "Invalid token") from None
        if not user or not accounts.enabled(db, user.id, payload):
            raise HTTPException(401, "Invalid token")
        authenticated(user.id)
        db.info["user_claims"] = payload
        return user

    live = ~Tenant.id.in_(select(RetiredTenant.tenant_id))

    def access(db, slug, user, write=False):
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        if not tenant:
            raise HTTPException(404, "Tenant not found")
        m = db.scalar(select(Membership).where(Membership.tenant_id == tenant.id, Membership.user_id == user.id))
        if not user.is_admin and (not m or (write and m.role not in ("owner", "maintainer", "publisher"))):
            raise HTTPException(403, "Insufficient tenant permissions")
        return tenant

    install_file_lifecycle(app, db_dep, current_user, access, artifact_writer, artifact_store, store, limits)
    install_dav(app, SessionLocal, store, artifact_store, settings.public_base_url)

    @app.put("/api/replication/backups/{name}", status_code=201)
    async def receive_replica(
        name: str,
        request: Request,
        authorization: str | None = Header(default=None),
        x_packsphere_sha256: str | None = Header(default=None),
        db: Session = Depends(db_dep),
    ):
        # Disabled unless an explicit long peer token is configured.
        secret = settings.backup_peer_token
        if (
            not secret
            or len(secret) < 32
            or not authorization
            or not hmac.compare_digest(authorization, "Bearer " + secret)
        ):
            raise HTTPException(401, "Replica authorization required")
        if (
            not NAME.fullmatch(name)
            or not x_packsphere_sha256
            or not re.fullmatch(r"[a-f0-9]{64}", x_packsphere_sha256)
        ):
            raise HTTPException(422, "Invalid backup metadata")
        cap = 2 * 1024 * 1024 * 1024
        with tempfile.TemporaryDirectory(prefix="packsphere-replica-") as tmp:
            source = Path(tmp) / name
            total = 0
            sha = hashlib.sha256()
            with source.open("wb") as out:
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > cap:
                        raise HTTPException(413, "Replica backup too large")
                    sha.update(chunk)
                    out.write(chunk)
            if not total or sha.hexdigest() != x_packsphere_sha256:
                raise HTTPException(422, "Replica checksum mismatch")
            existing = db.scalar(select(BackupRecord).where(BackupRecord.filename == name))
            if existing:
                if existing.sha256 != sha.hexdigest() or existing.size != total:
                    raise HTTPException(409, "Backup name conflict")
                return {"id": existing.id, "duplicate": True}
            try:
                write_file(settings, source, name)
            except Exception as exc:
                raise HTTPException(503, "Replica persistence failed") from exc
            try:
                row = BackupRecord(filename=name, sha256=sha.hexdigest(), size=total, backend=settings.storage_backend)
                db.add(row)
                audit_service.append_in_business_transaction(
                    db,
                    actor_id=None,
                    action="replication.backup.receive",
                    resource="/api/replication/backups/{name}",
                    method="PUT",
                    status_code=201,
                )
                db.commit()
                db.refresh(row)
            except Exception:
                db.rollback()
                delete_file(settings, name)
                raise
            return {"id": row.id, "replicated": True}

    def require_admin(user):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")

    # Administrator-controlled mirror definitions. Credentials are referenced by
    # protected file paths and never returned as file contents.
    mirror_root = store / "mirrors"
    mirror_config = mirror_root / "admin-mirrors.json"

    def _mirror_definitions():
        if not mirror_config.exists():
            return {"mirrors": []}
        return load_mirror_config(mirror_config)

    @app.get("/api/admin/mirrors")
    def admin_mirrors(user: User = Depends(current_user)):
        require_admin(user)
        definitions = _mirror_definitions()
        result = []
        for entry in definitions["mirrors"]:
            public = {
                k: v
                for k, v in entry.items()
                if not k.endswith("_file") and k not in ("password", "token", "secret", "access_key", "secret_key")
            }
            try:
                status = mirror_status(mirror_root, entry["name"])
            except (MirrorError, OSError) as exc:
                status = {"status": "error", "detail": str(exc)}
            result.append({"configuration": public, "status": status})
        return result

    @app.put("/api/admin/mirrors")
    def replace_admin_mirrors(payload: dict, user: User = Depends(current_user)):
        require_admin(user)
        if not isinstance(payload.get("mirrors"), list) or len(payload["mirrors"]) > 100:
            raise HTTPException(422, "Expected up to 100 mirrors")
        # Keep credentials out of the web interface: only managed files may hold secrets.
        for entry in payload["mirrors"]:
            if not isinstance(entry, dict) or any(
                key in entry for key in ("password", "token", "secret", "access_key", "secret_key")
            ):
                raise HTTPException(422, "Inline credentials are forbidden")
        mirror_root.mkdir(parents=True, exist_ok=True)
        if mirror_root.is_symlink() or mirror_config.is_symlink():
            raise HTTPException(409, "Unsafe mirror configuration path")
        fd, temp_path = tempfile.mkstemp(prefix=".mirror-settings-", dir=mirror_root)
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(payload, handle)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                load_mirror_config(temp_path)
            except (MirrorError, ValueError, KeyError, TypeError) as exc:
                raise HTTPException(422, str(exc)) from exc
            os.chmod(temp_path, 0o600)
            os.replace(temp_path, mirror_config)
            return {"saved": len(payload["mirrors"])}
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def _tenant_mirror(tenant_slug, mirror_name, db, user):
        access(db, tenant_slug, user)
        definitions = _mirror_definitions()["mirrors"]
        entry = next(
            (item for item in definitions if item["name"] == mirror_name and item.get("tenant_slug") == tenant_slug),
            None,
        )
        if entry is None:
            raise HTTPException(404, "Tenant mirror not found")
        directory = mirror_root / mirror_name
        pointer = directory / "CURRENT"
        if directory.is_symlink() or pointer.is_symlink() or not pointer.is_file():
            raise HTTPException(404, "Mirror snapshot unavailable")
        snapshot_name = pointer.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"snapshot-[a-f0-9]{32}", snapshot_name):
            raise HTTPException(409, "Invalid mirror snapshot pointer")
        inventory_file = directory / ("inventory-" + snapshot_name[9:] + ".json")
        if inventory_file.is_symlink() or not inventory_file.is_file():
            raise HTTPException(409, "Mirror inventory missing")
        try:
            inventory = json.loads(inventory_file.read_text(encoding="utf-8"))
            verify_mirror_snapshot(directory / snapshot_name, inventory)
        except (OSError, ValueError, TypeError, MirrorError) as exc:
            raise HTTPException(409, "Mirror integrity verification failed") from exc
        return directory / snapshot_name, inventory

    @app.get("/api/tenants/{slug}/mirrors")
    def tenant_mirrors(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        access(db, slug, user)
        return {"mirrors": [m["name"] for m in _mirror_definitions()["mirrors"] if m.get("tenant_slug") == slug]}

    @app.get("/api/tenants/{slug}/mirrors/{mirror_name}/files")
    def tenant_mirror_files(
        slug: str, mirror_name: str, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        _, inventory = _tenant_mirror(slug, mirror_name, db, user)
        return {"mirror": mirror_name, "files": inventory["files"]}

    @app.api_route("/api/tenants/{slug}/mirrors/{mirror_name}/download/{file_path:path}", methods=["GET", "HEAD"])
    def tenant_mirror_download(
        slug: str,
        mirror_name: str,
        file_path: str,
        request: Request,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        try:
            relative = safe_mirror_path(file_path)
        except MirrorError:
            raise HTTPException(422, "Unsafe mirror file path") from None
        snapshot, inventory = _tenant_mirror(slug, mirror_name, db, user)
        record = next((item for item in inventory["files"] if item["path"] == relative), None)
        if record is None:
            raise HTTPException(404, "Mirror file not found")
        path = snapshot / relative
        if path.is_symlink() or not path.is_file():
            raise HTTPException(409, "Unsafe mirror file")
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        return metered_repository_file(
            path, tenant.id, request, extra_headers={"X-Content-SHA256": record["sha256"], "Cache-Control": "no-store"}
        )

    def _mirror_package_auth(slug: str, authorization: str | None, db: Session):
        """Use existing scoped, expiring and revocable tenant service credentials.

        Basic username is the literal 'token'; the password is a ps_ service
        token. APT auth.conf and DNF credentials can supply it without URL
        query secrets. Bearer is supported for scripted clients.
        """
        if authorization and authorization.startswith("Basic "):
            try:
                raw = base64.b64decode(authorization[6:], validate=True).decode("utf-8")
                username, password = raw.split(":", 1)
            except (ValueError, UnicodeError, base64.binascii.Error):
                raise HTTPException(401, "Invalid repository credentials") from None
            if username != "token" or not password.startswith("ps_"):
                raise HTTPException(401, "Invalid repository credentials")
            authorization = "Bearer " + password
        return authenticate_service_token(slug, authorization, db)

    @app.api_route("/repositories/mirrors/{slug}/{mirror_name}/{file_path:path}", methods=["GET", "HEAD"])
    def mirror_package_file(
        slug: str,
        mirror_name: str,
        file_path: str,
        request: Request,
        authorization: str | None = Header(default=None),
        db: Session = Depends(db_dep),
    ):
        """Read-only Debian/RPM mirror tree, including Release and repodata.

        The source repository must already contain valid signed metadata;
        PackSphere does not synthesize, sign or rewrite it here.
        """
        _mirror_package_auth(slug, authorization, db)
        try:
            relative = safe_mirror_path(file_path)
        except MirrorError:
            raise HTTPException(422, "Unsafe repository path") from None
        snapshot, inventory = _tenant_mirror_for_service(slug, mirror_name, db)
        record = next((i for i in inventory["files"] if i["path"] == relative), None)
        if record is None:
            raise HTTPException(404, "Repository file not found")
        path = snapshot / relative
        if not path.is_file() or path.is_symlink():
            raise HTTPException(409, "Repository file integrity failure")
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        return metered_repository_file(
            path, tenant.id, request, extra_headers={"X-Content-SHA256": record["sha256"], "Cache-Control": "no-store"}
        )

    def _tenant_mirror_for_service(tenant_slug, mirror_name, db):
        definitions = _mirror_definitions()["mirrors"]
        entry = next(
            (item for item in definitions if item["name"] == mirror_name and item.get("tenant_slug") == tenant_slug),
            None,
        )
        if entry is None:
            raise HTTPException(404, "Tenant mirror not found")
        directory = mirror_root / mirror_name
        pointer = directory / "CURRENT"
        if directory.is_symlink() or pointer.is_symlink() or not pointer.is_file():
            raise HTTPException(404, "Mirror snapshot unavailable")
        snapshot_name = pointer.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"snapshot-[a-f0-9]{32}", snapshot_name):
            raise HTTPException(409, "Invalid mirror snapshot pointer")
        inventory_file = directory / ("inventory-" + snapshot_name[9:] + ".json")
        if inventory_file.is_symlink() or not inventory_file.is_file():
            raise HTTPException(409, "Mirror inventory missing")
        try:
            inventory = json.loads(inventory_file.read_text(encoding="utf-8"))
            verify_mirror_snapshot(directory / snapshot_name, inventory)
        except (OSError, ValueError, TypeError, MirrorError) as exc:
            raise HTTPException(409, "Mirror integrity verification failed") from exc
        return directory / snapshot_name, inventory

    def _enqueue_admin_job_atomic(db, user, kind, payload, action, resource):
        """Commit queue admission and its audit record as one SQL transaction."""
        try:
            job_id = enqueue_in_transaction(db, kind, payload, user.id)
            audit_service.append_in_business_transaction(
                db, actor_id=user.id, action=action, resource=resource, method="POST", status_code=202
            )
            db.commit()
            return job_id
        except Exception:
            db.rollback()
            raise

    @app.post("/api/admin/mirrors/{mirror_name}/run", status_code=202)
    def admin_run_mirror(
        mirror_name: str, dry_run: bool = True, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        require_admin(user)
        definitions = _mirror_definitions()["mirrors"]
        entry = next((item for item in definitions if item["name"] == mirror_name), None)
        if entry is None:
            raise HTTPException(404, "Mirror not configured")
        job_id = _enqueue_admin_job_atomic(
            db,
            user,
            "mirror",
            {"name": mirror_name, "dry_run": dry_run},
            "admin.mirror.run",
            "/api/admin/mirrors/{mirror_name}/run",
        )
        return {"job_id": job_id, "status": "queued", "dry_run": dry_run}

    def _mirror_job_view(job):
        payload = json.loads(job.payload)
        return {
            "id": job.id,
            "mirror": payload.get("name"),
            "dry_run": payload.get("dry_run"),
            "status": job.status,
            "attempts": job.attempts,
            "last_error": job.last_error,
            "created_at": job.created_at,
            "started_at": job.started_at,
            "finished_at": job.finished_at,
        }

    @app.post("/api/admin/oci-replicas/{name}/run", status_code=202)
    def admin_run_oci_replica(
        name: str, dry_run: bool = False, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        require_admin(user)
        from .oci_replica import load_definition, ReplicaError

        try:
            load_definition(settings.storage_root, name)
        except (ReplicaError, OSError, ValueError) as exc:
            raise HTTPException(422, "Invalid or unavailable OCI replica definition") from exc
        job_id = _enqueue_admin_job_atomic(
            db,
            user,
            "oci_replica",
            {"name": name, "dry_run": dry_run},
            "admin.oci_replica.run",
            "/api/admin/oci-replicas/{name}/run",
        )
        return {"job_id": job_id, "status": "queued", "dry_run": dry_run}

    @app.get("/api/admin/mirrors/jobs")
    def admin_mirror_jobs(
        limit: int = 20, mirror: str | None = None, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        require_admin(user)
        if not 1 <= limit <= 100:
            raise HTTPException(422, "Invalid page size")
        stmt = select(GlobalJob).where(GlobalJob.kind == "mirror").order_by(GlobalJob.id.desc())
        # Filter after a bounded candidate scan; payload is JSON and has no portable indexed key.
        jobs = list(db.scalars(stmt.limit(500)))
        if mirror is not None:
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", mirror):
                raise HTTPException(422, "Invalid mirror")
            jobs = [j for j in jobs if json.loads(j.payload).get("name") == mirror]
        return {"jobs": [_mirror_job_view(j) for j in jobs[:limit]]}

    @app.get("/api/admin/mirrors/jobs/{job_id}/report")
    def admin_mirror_job_report(job_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        job = db.get(GlobalJob, job_id)
        if not job or job.kind != "mirror":
            raise HTTPException(404, "Mirror job not found")
        from .mirror_job_reports import read_report

        return {
            "job_id": job_id,
            "status": job.status,
            "progress": read_report(settings.storage_root, job_id),
            "attempts": job.attempts,
            "last_error": job.last_error,
        }

    @app.get("/api/admin/mirrors/jobs/{job_id}/download")
    def admin_download_mirror_report(job_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        job = db.get(GlobalJob, job_id)
        if not job or job.kind != "mirror":
            raise HTTPException(404, "Mirror job not found")
        from .mirror_job_reports import download_report
        from fastapi.responses import Response

        payload = download_report(settings.storage_root, job_id)
        if payload is None:
            raise HTTPException(404, "Diagnostic report not available")
        return Response(
            payload,
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="mirror-job-{job_id}.json"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.post("/api/admin/mirrors/jobs/{job_id}/retry", status_code=202)
    def admin_mirror_retry(job_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        job = db.get(GlobalJob, job_id)
        if not job or job.kind != "mirror":
            raise HTTPException(404, "Mirror job not found")
        if job.status != "failed":
            raise HTTPException(409, "Only failed jobs may be retried")
        payload = json.loads(job.payload)
        if not any(m["name"] == payload.get("name") for m in _mirror_definitions()["mirrors"]):
            raise HTTPException(409, "Mirror no longer configured")
        new_id = _enqueue_admin_job_atomic(
            db, user, "mirror", payload, "admin.mirror.retry", "/api/admin/mirrors/jobs/{job_id}/retry"
        )
        return {"job_id": new_id, "status": "queued", "retried_from": job_id}

    class AuditSettingsUpdate(BaseModel):
        retention_days: int | None = None
        page_size: int | None = None

    @app.get("/api/admin/audit/settings")
    def audit_settings(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        return audit_service.settings(db)

    @app.patch("/api/admin/audit/settings")
    def update_audit_settings(
        data: AuditSettingsUpdate, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        require_admin(user)
        try:
            result = audit_service.configure(db, days=data.retention_days, page_size=data.page_size, commit=False)
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                action="admin.audit.settings.update",
                resource="/api/admin/audit/settings",
                method="PATCH",
                status_code=200,
            )
            db.commit()
            return result
        except ValueError as exc:
            db.rollback()
            raise HTTPException(422, str(exc)) from exc
        except Exception:
            db.rollback()
            raise

    @app.get("/api/admin/audit")
    def audit_records(
        page: int = 1,
        page_size: int | None = None,
        actor_id: int | None = None,
        tenant_id: int | None = None,
        action: str | None = None,
        outcome: str | None = None,
        q: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        require_admin(user)
        if q and len(q) > 100:
            raise HTTPException(422, "Search query too long")
        try:
            stmt = audit_service.query(
                db,
                actor_id=actor_id,
                tenant_id=tenant_id,
                action=action,
                outcome=outcome,
                q=q,
                since=since,
                until=until,
            )
            return audit_service.page(db, stmt, page_number=page, page_size=page_size)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/admin/audit/summary")
    def audit_summary(
        actor_id: int | None = None,
        tenant_id: int | None = None,
        action: str | None = None,
        outcome: str | None = None,
        q: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        require_admin(user)
        try:
            stmt = audit_service.query(
                db,
                actor_id=actor_id,
                tenant_id=tenant_id,
                action=action,
                outcome=outcome,
                q=q,
                since=since,
                until=until,
            )
            return audit_service.summary(db, stmt)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/admin/audit/export")
    def audit_export(
        actor_id: int | None = None,
        tenant_id: int | None = None,
        action: str | None = None,
        outcome: str | None = None,
        q: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        require_admin(user)
        if q and len(q) > 100:
            raise HTTPException(422, "Search query too long")
        try:
            stmt = audit_service.query(
                db,
                actor_id=actor_id,
                tenant_id=tenant_id,
                action=action,
                outcome=outcome,
                q=q,
                since=since,
                until=until,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return StreamingResponse(
            iter([audit_service.export_csv(db, stmt)]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="packsphere-audit.csv"', "Cache-Control": "no-store"},
        )

    @app.post("/api/admin/audit/purge")
    def audit_purge(
        dry_run: bool = True,
        before: datetime | None = None,
        keep_latest: int | None = None,
        batch_size: int = 500,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        require_admin(user)
        try:
            result = audit_service.purge(
                db, dry_run=dry_run, before=before, keep_latest=keep_latest, batch_size=batch_size, commit=False
            )
            if not dry_run:
                audit_service.append_in_business_transaction(
                    db,
                    actor_id=user.id,
                    action="admin.audit.purge",
                    resource="/api/admin/audit/purge",
                    method="POST",
                    status_code=200,
                )
                db.commit()
            return result
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/admin/backups", status_code=201)
    def backup_now(user: User = Depends(current_user)):
        require_admin(user)
        try:
            with immediate(SessionLocal, settings.max_concurrent_jobs, "backup", user.id):
                ident = create_backup(settings, SessionLocal)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(503, f"Database backup failed: {type(exc).__name__}") from exc
        return {"id": ident, "created": True}

    @app.get("/api/admin/backups")
    def list_backups(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        return [
            {
                "id": r.id,
                "filename": r.filename,
                "size": r.size,
                "sha256": r.sha256,
                "backend": r.backend,
                "created_at": r.created_at,
                "state": r.state,
            }
            for r in db.scalars(select(BackupRecord).order_by(BackupRecord.id.desc()))
        ]

    @app.get("/api/admin/backups/settings")
    def backup_settings(user: User = Depends(current_user)):
        require_admin(user)
        return {
            "enabled": settings.backup_enabled,
            "interval_hours": settings.backup_interval_hours,
            "retention_days": settings.backup_retention_days,
            "path": str(settings.backup_path or Path(settings.storage_root) / "backup")
            if settings.storage_backend != "s3"
            else settings.backup_prefix,
            "backend": settings.storage_backend,
        }

    @app.get("/api/admin/backups/{backup_id}/download")
    def download_backup(backup_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        row = db.get(BackupRecord, backup_id)
        if not row or row.state != "ready":
            raise HTTPException(404, "Backup not found")
        try:
            with read_file(settings, row.filename) as path:
                data = path.read_bytes()
        except Exception as exc:
            raise HTTPException(503, "Backup unavailable") from exc
        if hashlib.sha256(data).hexdigest() != row.sha256 or len(data) != row.size:
            raise HTTPException(409, "Backup integrity verification failed")
        return StreamingResponse(
            iter([data]),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{row.filename}"', "Cache-Control": "no-store"},
        )

    @app.delete("/api/admin/backups/{backup_id}")
    def delete_backup(backup_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        require_admin(user)
        row = db.get(BackupRecord, backup_id)
        if not row:
            raise HTTPException(404, "Backup not found")
        try:
            delete_file(settings, row.filename)
        except Exception as exc:
            raise HTTPException(503, "Backup removal failed") from exc
        try:
            db.delete(row)
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                action="admin.backup.delete",
                resource="/api/admin/backups/{backup_id}",
                method="DELETE",
                status_code=200,
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return {"deleted": True}

    @app.post("/api/admin/backups/cleanup")
    def run_backup_cleanup(dry_run: bool = True, user: User = Depends(current_user)):
        require_admin(user)
        return {"backup_ids": cleanup_backups(settings, SessionLocal, dry_run=dry_run), "dry_run": dry_run}

    readiness = Readiness(engine, store, artifact_store)

    @app.get("/readyz")
    async def ready():
        if not await readiness.ready():
            raise HTTPException(503, "Dependencies unavailable", headers={"Cache-Control": "no-store"})
        return {"status": "ready"}

    @app.get("/healthz")
    def health():
        return {"status": "ok", "version": VERSION, "revision": REVISION}

    @app.get("/api/info")
    def info():
        return {
            "name": "PackSphere",
            "version": VERSION,
            "revision": REVISION,
            "release_channel": RELEASE_CHANNEL,
            "creator": CREATOR,
            "storage_backend": settings.storage_backend,
            "repository_storage": settings.registry_backend,
            "oci_storage": settings.registry_backend,
            "features": ["file-hosting", "multi-tenant", "accounting"],
        }

    @app.post("/api/login")
    def login(data: Login, db: Session = Depends(db_dep)):
        user = db.scalar(select(User).where(User.username == data.username))
        if not user or not accounts.enabled(db, user.id) or not _verify_password(user.password_hash, data.password):
            raise HTTPException(401, "Invalid credentials")
        return {
            "access_token": encode_token(settings.jwt_secret, user.id, settings.token_minutes, epoch=accounts.epoch(db, user.id)),
            "token_type": "bearer",
            "expires_in": settings.token_minutes * 60,
        }

    @app.post("/api/me/password")
    def change_password(data: PasswordChange, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not _verify_password(user.password_hash, data.current_password):
            raise HTTPException(403, "Incorrect password")
        if len(data.new_password) < 12:
            raise HTTPException(422, "Password must be at least 12 characters")
        accounts.revoke(db, user.id, credentials=True)
        user.password_hash = passwords.hash(data.new_password)
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            action="account.password.change",
            resource="/api/me/password",
            method="POST",
            status_code=200,
        )
        db.commit()
        return {"changed": True}

    @app.get("/api/me")
    def me(user: User = Depends(current_user)):
        return {"id": user.id, "username": user.username, "is_admin": user.is_admin}

    @app.post("/api/me/dav-tokens", status_code=201)
    def issue_dav_token(data: DavTokenNew, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        accounts.identity_lock(db)
        if not accounts.enabled(db, user.id, db.info["user_claims"]):
            raise HTTPException(401, "Session revoked")
        if not 1 <= data.lifetime_minutes <= 43200 or not 1 <= len(data.label) <= 100:
            raise HTTPException(422, "Invalid token lifetime or label")
        if (
            len(data.tenants) > 100
            or len(data.projects) > 100
            or any(not SLUG.fullmatch(x) for x in data.tenants + data.projects)
        ):
            raise HTTPException(422, "Invalid tenant/project filter")
        if user.is_admin:
            chosen = data.tenants or list(db.scalars(select(Tenant.slug).where(live)))
        else:
            allowed = set(
                db.scalars(
                    select(Tenant.slug)
                    .join(Membership, Membership.tenant_id == Tenant.id)
                    .where(Membership.user_id == user.id, live)
                )
            )
            chosen = data.tenants or sorted(allowed)
            if not set(chosen).issubset(allowed):
                raise HTTPException(403, "Unauthorized tenant")
        if data.protocol not in ("dav", "sftp"):
            raise HTTPException(422, "Invalid mount protocol")
        raw = ("psdav_" if data.protocol == "dav" else "pssftp_") + secrets.token_urlsafe(40)
        expires = datetime.now(timezone.utc) + timedelta(minutes=data.lifetime_minutes)
        row = DavCredential(
            user_id=user.id,
            digest=hashlib.sha256(raw.encode()).hexdigest(),
            label=data.label,
            tenants=json.dumps(chosen),
            projects=json.dumps(data.projects),
            expires_at=expires,
        )
        db.add(row)
        if data.protocol == "sftp":
            db.flush()
            db.add(SFTPMount(credential_id=row.id))
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            action="account." + data.protocol + ".issue",
            resource="/api/me/dav-tokens",
            method="POST",
            status_code=201,
        )
        db.commit()
        db.refresh(row)
        return {
            "id": row.id,
            "token": raw,
            "expires_at": expires,
            "tenants": chosen,
            "projects": data.projects,
            "protocol": data.protocol,
            "read_only": True,
        }

    @app.get("/api/me/dav-tokens")
    def list_dav_tokens(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        return [
            {
                "id": x.id,
                "label": x.label,
                "protocol": "sftp" if mount else "dav",
                "expires_at": x.expires_at,
                "revoked": x.revoked,
                "tenants": json.loads(x.tenants),
                "projects": json.loads(x.projects),
            }
            for x, mount in db.execute(select(DavCredential, SFTPMount).outerjoin(SFTPMount).where(DavCredential.user_id == user.id))
        ]

    @app.delete("/api/me/dav-tokens/{token_id}")
    def revoke_dav_token(token_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        row = db.scalar(select(DavCredential).where(DavCredential.id == token_id, DavCredential.user_id == user.id))
        if not row:
            raise HTTPException(404, "Token not found")
        row.revoked = True
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            action="account.dav.revoke",
            resource="/api/me/dav-tokens/{token_id}",
            method="DELETE",
            status_code=200,
        )
        db.commit()
        return {"revoked": True}

    class UserQuotaUpdate(BaseModel):
        quota_bytes: int | None

    class LimitsUpdate(BaseModel):
        max_upload_bytes: int | None = None
        max_concurrent_jobs: int | None = None
        default_user_quota_bytes: int | None = None

    @app.get("/api/admin/settings/limits")
    def get_limits(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        return limits(db)

    @app.patch("/api/admin/settings/limits")
    def change_limits(update: LimitsUpdate, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        for key, value in update.model_dump(exclude_none=True).items():
            if value <= 0 or (key == "max_concurrent_jobs" and value > 128):
                raise HTTPException(422, "Invalid limit")
            if key == "max_upload_bytes" and value > 100 * 1024**3:
                raise HTTPException(422, "Upload limit too large")
            entry = db.get(ServerOption, key)
            if entry:
                entry.value = value
            else:
                db.add(ServerOption(key=key, value=value))
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            action="admin.limits.update",
            resource="/api/admin/settings/limits",
            method="PATCH",
            status_code=200,
        )
        db.commit()
        return limits(db)

    @app.patch("/api/admin/users/{user_id}/quota")
    def set_user_quota(
        user_id: int, update: UserQuotaUpdate, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        lock_user(db, user_id)
        target = db.get(User, user_id, populate_existing=True)
        if not target:
            raise HTTPException(404, "User not found")
        if update.quota_bytes is not None and update.quota_bytes < 0:
            raise HTTPException(422, "Invalid quota")
        target.quota_bytes = update.quota_bytes
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            action="admin.user.quota",
            resource="/api/admin/users/{user_id}/quota",
            method="PATCH",
            status_code=200,
        )
        db.commit()
        return {"id": target.id, "quota_bytes": target.quota_bytes}

    # Storage admission API: durable, idempotent reservations for upload clients.
    class ReservationNew(BaseModel):
        bytes: int
        key: str
        ttl_seconds: int = 1800

    @app.post("/api/tenants/{slug}/reservations", status_code=201)
    def reserve_storage(
        slug: str, data: ReservationNew, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user, True)
        try:
            entry = reserve(db, tenant.id, user.id, data.bytes, data.key, data.ttl_seconds, storage_root=store)
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                tenant_id=tenant.id,
                action="storage.reservation.create",
                resource="/api/tenants/{slug}/reservations",
                method="POST",
                status_code=201,
            )
            db.commit()
        except ReservationError as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from exc
        return {"id": entry.id, "bytes": entry.bytes_reserved, "state": entry.state, "expires_at": entry.expires_at}

    @app.get("/api/tenants/{slug}/reservations")
    def list_storage_reservations(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        from .db import StorageReservation

        tenant = access(db, slug, user)
        rows = db.scalars(
            select(StorageReservation)
            .where(StorageReservation.tenant_id == tenant.id)
            .order_by(StorageReservation.created_at.desc())
            .limit(100)
        )
        return [{"id": x.id, "bytes": x.bytes_reserved, "state": x.state, "expires_at": x.expires_at} for x in rows]

    @app.get("/api/tenants/{slug}/reservations/stats")
    def storage_reservation_stats(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        from .reservations import stats

        return stats(db, access(db, slug, user).id)

    @app.post("/api/tenants/{slug}/reservations/{rid}/commit")
    def commit_storage_reservation(
        slug: str, rid: str, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user, True)
        try:
            row = transition(db, rid, tenant.id, "committed")
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                tenant_id=tenant.id,
                action="storage.reservation.commit",
                resource="/api/tenants/{slug}/reservations/{rid}/commit",
                method="POST",
                status_code=200,
            )
            db.commit()
        except ReservationError as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from exc
        return {"id": row.id, "state": row.state}

    @app.delete("/api/tenants/{slug}/reservations/{rid}")
    def cancel_storage_reservation(
        slug: str, rid: str, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user, True)
        try:
            row = transition(db, rid, tenant.id, "cancelled")
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                tenant_id=tenant.id,
                action="storage.reservation.cancel",
                resource="/api/tenants/{slug}/reservations/{rid}",
                method="DELETE",
                status_code=200,
            )
            db.commit()
        except ReservationError as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from exc
        return {"id": row.id, "state": row.state}

    @app.post("/api/admin/reservations/cleanup")
    def cleanup_reservations(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        from .reservations import cleanup

        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        count = cleanup(db)
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            action="storage.reservation.cleanup",
            resource="/api/admin/reservations/cleanup",
            method="POST",
            status_code=200,
        )
        db.commit()
        return {"expired": count}

    @app.post("/api/admin/jobs/backup", status_code=202)
    def queue_backup(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        return {
            "job_id": _enqueue_admin_job_atomic(
                db, user, "backup", {}, "admin.backup.enqueue", "/api/admin/jobs/backup"
            ),
            "status": "queued",
        }

    @app.get("/api/admin/jobs")
    def list_global_jobs(
        before: int | None = Query(None, gt=0, le=9223372036854775807),
        status: str | None = None,
        limit: int = Query(100, ge=1, le=100),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        require_admin(user)
        statement = select(GlobalJob).order_by(GlobalJob.id.desc())
        if before is not None:
            statement = statement.where(GlobalJob.id < before)
        if status is not None:
            if status not in {"queued", "running", "completed", "failed", "cancelled", "acknowledged"}:
                raise HTTPException(422, "Unknown job state")
            statement = statement.where(GlobalJob.status == status)
        return [
            {"id": j.id, "kind": j.kind, "status": j.status, "attempts": j.attempts or 0, "last_error": j.last_error}
            for j in db.scalars(statement.limit(limit))
        ]

    @app.post("/api/admin/jobs/{job_id}/retry")
    def retry_global_job(job_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        # Lock the row across status validation, audit insertion and commit so
        # concurrent retries cannot both accept the same failed job.
        try:
            job = db.scalar(select(GlobalJob).where(GlobalJob.id == job_id).with_for_update())
            if not job:
                raise HTTPException(404, "Job not found")
            if job.status != "failed" or job.kind.startswith("direct."):
                raise HTTPException(409, "Only failed jobs can be retried")
            job.status = "queued"
            job.attempts = 0
            job.last_error = None
            job.lease_until = None
            job.lease_token = None
            job.started_at = None
            job.finished_at = None
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                action="admin.job.retry",
                resource="/api/admin/jobs/{job_id}/retry",
                method="POST",
                status_code=200,
            )
            db.commit()
            return {"id": job.id, "status": job.status}
        except Exception:
            db.rollback()
            raise

    install_operations(app, db_dep, current_user, require_admin, settings, SessionLocal, store)
    install_sandbox(app, db_dep, current_user, require_admin, settings)
    stripe_test.install(app, db_dep, current_user, require_admin, settings)
    accounts.install_accounts(app, db_dep, current_user, access, require_admin)

    @app.get("/api/users")
    def list_users(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        return [
            {"id": u.id, "username": u.username, "is_admin": u.is_admin, "quota_bytes": u.quota_bytes,
             **accounts.account_fields(state)}
            for u, state in db.execute(select(User, AccountState).outerjoin(AccountState).order_by(User.username))
        ]

    @app.post("/api/users", status_code=201)
    def add_user(data: Registration, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not user.is_admin:
            raise HTTPException(403, "Administrator required")
        if not 3 <= len(data.username) <= 128 or len(data.password) < 12:
            raise HTTPException(422, "Username or password invalid")
        entry = User(
            username=data.username,
            password_hash=passwords.hash(data.password),
            quota_bytes=limits(db)["default_user_quota_bytes"],
        )
        db.add(entry)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Username exists") from None
        audit_service.append_in_business_transaction(
            db, actor_id=user.id, action="admin.user.create", resource="/api/users", method="POST", status_code=201
        )
        db.commit()
        return {"id": entry.id, "username": entry.username}

    @app.post("/api/tenants", status_code=201)
    def create_tenant(data: TenantNew, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if not SLUG.fullmatch(data.slug) or (data.quota_bytes is not None and data.quota_bytes <= 0):
            raise HTTPException(422, "Invalid slug or quota")
        accounts.identity_lock(db)
        if not accounts.enabled(db, user.id):
            raise HTTPException(401, "Account disabled")
        tenant = Tenant(
            slug=data.slug,
            owner_id=user.id,
            quota_bytes=data.quota_bytes
            if data.quota_bytes is not None
            else (None if user.is_admin else limits(db)["default_user_quota_bytes"]),
        )
        db.add(tenant)
        try:
            db.flush()
            db.add(Membership(tenant_id=tenant.id, user_id=user.id, role="owner"))
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                tenant_id=tenant.id,
                action="tenant.create",
                resource="/api/tenants",
                method="POST",
                status_code=201,
            )
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Tenant exists") from None
        return {"slug": tenant.slug, "id": tenant.id}

    @app.post("/api/tenants/{slug}/members", status_code=201)
    def add_member(slug: str, data: MembershipNew, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        accounts.identity_lock(db)
        if not accounts.enabled(db, user.id, db.info["user_claims"]):
            raise HTTPException(401, "Session revoked")
        tenant = access(db, slug, user)
        member = db.scalar(select(Membership).where(Membership.tenant_id == tenant.id, Membership.user_id == user.id))
        if not user.is_admin and (not member or member.role != "owner"):
            raise HTTPException(403, "Owner required")
        if data.role not in ("owner", "maintainer", "publisher", "reader"):
            raise HTTPException(422, "Invalid role")
        target = db.scalar(select(User).where(User.username == data.username))
        if not target or not accounts.enabled(db, target.id):
            raise HTTPException(404, "User not found")
        db.add(Membership(tenant_id=tenant.id, user_id=target.id, role=data.role))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Already a member") from None
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            tenant_id=tenant.id,
            action="tenant.member.add",
            resource="/api/tenants/{slug}/members",
            method="POST",
            status_code=201,
        )
        db.commit()
        return {"username": target.username, "role": data.role}

    @app.post("/api/tenants/{slug}/credentials", status_code=201)
    def issue_credential(
        slug: str, data: CredentialNew, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        accounts.identity_lock(db)
        if not accounts.enabled(db, user.id, db.info["user_claims"]):
            raise HTTPException(401, "Session revoked")
        tenant = access(db, slug, user, True)
        if (
            not 1 <= len(data.label) <= 100
            or data.scope not in ("upload", "publish", "read")
            or not 1 <= data.lifetime_minutes <= 43200
        ):
            raise HTTPException(422, "Invalid credential parameters")
        raw = "ps_" + secrets.token_urlsafe(32)
        item = ApiCredential(
            tenant_id=tenant.id,
            creator_id=user.id,
            label=data.label,
            digest=hashlib.sha256(raw.encode()).hexdigest(),
            scope=data.scope,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=data.lifetime_minutes),
        )
        db.add(item)
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            tenant_id=tenant.id,
            action="tenant.credential.issue",
            resource="/api/tenants/{slug}/credentials",
            method="POST",
            status_code=201,
        )
        db.commit()
        db.refresh(item)
        return {"id": item.id, "token": raw, "expires_at": item.expires_at, "scope": item.scope}

    class GitHubExchange(BaseModel):
        id_token: str
        scope: str = "upload"

    @app.post("/api/ci/{slug}/github-oidc/exchange")
    def exchange_github_oidc(slug: str, data: GitHubExchange, db: Session = Depends(db_dep)):
        accounts.identity_lock(db)
        if data.scope not in ("upload", "publish"):
            raise HTTPException(422, "Invalid scope")
        if not settings.github_oidc_rules or settings.github_oidc_rules == "[]":
            raise HTTPException(403, "GitHub OIDC is not configured")
        try:
            claims = verify_github_token(data.id_token, settings.github_oidc_audience)
        except Exception:
            raise HTTPException(401, "OIDC verification failed") from None
        if not authorized_claims(claims, settings.github_oidc_rules, slug, data.scope):
            raise HTTPException(403, "Untrusted GitHub workflow")
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        if not tenant:
            raise HTTPException(404, "Tenant unavailable")
        owner = db.get(User, tenant.owner_id)
        if owner is None or not accounts.enabled(db, owner.id):
            raise HTTPException(503, "Owner unavailable")
        raw = "ps_" + secrets.token_urlsafe(32)
        expires = datetime.now(timezone.utc) + timedelta(minutes=10)
        credential = ApiCredential(
            tenant_id=tenant.id,
            creator_id=owner.id,
            label="GitHub OIDC repo_id=" + str(claims["repository_id"]),
            digest=hashlib.sha256(raw.encode()).hexdigest(),
            scope=data.scope,
            expires_at=expires,
        )
        db.add(credential)
        audit_service.append_in_business_transaction(
            db,
            actor_id=owner.id,
            tenant_id=tenant.id,
            action="tenant.credential.oidc.issue",
            resource="/api/ci/{slug}/github-oidc/exchange",
            method="POST",
            status_code=200,
        )
        db.commit()
        return {"access_token": raw, "token_type": "bearer", "expires_in": 600, "scope": data.scope}

    @app.get("/api/tenants/{slug}/credentials")
    def credentials(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user, True)
        return [
            {"id": c.id, "label": c.label, "scope": c.scope, "revoked": c.revoked, "expires_at": c.expires_at}
            for c in db.scalars(select(ApiCredential).where(ApiCredential.tenant_id == tenant.id))
        ]

    @app.delete("/api/tenants/{slug}/credentials/{credential_id}")
    def revoke_credential(
        slug: str, credential_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user, True)
        item = db.scalar(
            select(ApiCredential).where(ApiCredential.tenant_id == tenant.id, ApiCredential.id == credential_id)
        )
        if not item:
            raise HTTPException(404, "Credential not found")
        item.revoked = True
        audit_service.append_in_business_transaction(
            db,
            actor_id=user.id,
            tenant_id=tenant.id,
            action="tenant.credential.revoke",
            resource="/api/tenants/{slug}/credentials/{credential_id}",
            method="DELETE",
            status_code=200,
        )
        db.commit()
        return {"revoked": True}

    def service_principal(
        slug: str, authorization: str | None, db: Session, need_publish: bool = False, need_upload: bool = False
    ):
        if not authorization or not authorization.startswith("Bearer ps_"):
            raise HTTPException(401, "Service token required")
        digest = hashlib.sha256(authorization[7:].encode()).hexdigest()
        row = db.scalar(select(ApiCredential).where(ApiCredential.digest == digest))
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        if not tenant or not row or row.revoked or row.tenant_id != tenant.id:
            raise HTTPException(401, "Invalid service token")
        creator = db.get(User, row.creator_id)
        if not creator or not accounts.enabled(db, creator.id):
            raise HTTPException(401, "Inactive service principal")
        if not creator.is_admin:
            access(db, slug, creator, write=need_upload or need_publish)
        expiry = row.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            raise HTTPException(401, "Service token expired")
        if need_publish and row.scope != "publish":
            raise HTTPException(403, "Publish permission required")
        if need_upload and row.scope not in ("upload", "publish"):
            raise HTTPException(403, "Upload permission required")
        return tenant, authenticated(row.creator_id)

    def authenticate_service_token(slug, authorization, db, need_publish=False):
        return service_principal(slug, authorization, db, need_publish=need_publish)[0]

    @app.post("/api/ci/{slug}/artifacts/{name}", status_code=201)
    async def ci_upload(
        slug: str,
        name: str,
        file: UploadFile = File(...),
        visibility: str = "public",
        authorization: str | None = Header(default=None),
        db: Session = Depends(db_dep),
    ):
        tenant, uploader_id = service_principal(slug, authorization, db, need_upload=True)
        if not name or name in (".", "..") or "/" in name or "\\" in name or len(name) > 250:
            raise HTTPException(422, "Invalid artifact name")
        if visibility not in ("public", "private"):
            raise HTTPException(422, "Invalid visibility")
        if db.scalar(select(Artifact.id).where(Artifact.tenant_id == tenant.id, Artifact.name == name)):
            raise HTTPException(409, "Artifact already exists")
        with artifact_writer(db) as verify_fence:
            target = store / str(tenant.id)
            target.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target, prefix=".incoming-")
            size = 0
            digest = hashlib.sha256()
            try:
                with os.fdopen(fd, "wb") as output:
                    while chunk := await file.read(1024 * 1024):
                        size += len(chunk)
                        if size > limits(db)["max_upload_bytes"]:
                            raise HTTPException(413, "Upload exceeds server limit")
                        output.write(chunk)
                        digest.update(chunk)
                    output.flush()
                    os.fsync(output.fileno())
                sha = digest.hexdigest()
                publication_id, reservation = admit_artifact(db, tenant.id, uploader_id, name, sha, size)
                verify_fence()
                artifact_store.put(tenant.id, sha, Path(tmp))
                if os.path.exists(tmp):
                    os.unlink(tmp)
                item = Artifact(
                    tenant_id=tenant.id, name=name, sha256=sha, size=size, visibility=visibility, uploader_id=uploader_id
                )
                db.add(item)
                db.flush()
                account_artifact_upload(db, item)
                if reservation:
                    transition(db, reservation.id, tenant.id, "committed")
                if publication_id:
                    publication_state(db, tenant.id, publication_id, "stored")
                    publication_state(db, tenant.id, publication_id, "committed")
                audit_service.append_in_business_transaction(
                    db,
                    actor_id=uploader_id,
                    tenant_id=tenant.id,
                    action="ci.artifact.upload",
                    resource="/api/ci/{slug}/artifacts/{name}",
                    method="POST",
                    status_code=201,
                )
                verify_fence()
                db.commit()
                return {"name": name, "sha256": sha, "size": size, "visibility": visibility}
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)

    @app.post("/api/ci/{slug}/publish", status_code=201)
    def ci_publish(
        slug: str, data: PublishRequest, authorization: str | None = Header(default=None), db: Session = Depends(db_dep)
    ):
        tenant = authenticate_service_token(slug, authorization, db, need_publish=True)
        if not all(SAFE.fullmatch(x) for x in (data.project, data.channel, data.distribution)):
            raise HTTPException(422, "Invalid coordinates")
        if not 1 <= len(data.artifact_names) <= 100:
            raise HTTPException(422, "Invalid artifact list")
        artifacts = []
        for name in data.artifact_names:
            item = db.scalar(select(Artifact).where(Artifact.tenant_id == tenant.id, Artifact.name == name))
            if not item:
                raise HTTPException(404, f"Artifact unavailable: {name}")
            if item.visibility != "public":
                raise HTTPException(422, "Only public artifacts may be published")
            artifacts.append((name, item.sha256))
        try:
            with immediate(SessionLocal, settings.max_concurrent_jobs, "publish", None), ExitStack() as stack:
                paths = [
                    (name, stack.enter_context(artifact_store.materialize(tenant.id, digest)))
                    for name, digest in artifacts
                ]
                result = publish(
                    store,
                    tenant.id,
                    data.project,
                    data.kind,
                    data.channel,
                    data.distribution,
                    paths,
                    data.gpg_fingerprint,
                    meter=PublishMeter(db, tenant.id, lambda result: account_repository_publish(db, tenant.id, result)),
                    **recovery_fence_kwargs,
                )
                return result
        except (PublishError, StorageError) as exc:
            raise HTTPException(422, str(exc)) from exc

    def oci_lookup(slug: str):
        with SessionLocal() as session:
            tenant = session.scalar(select(Tenant).where(Tenant.slug == slug, live))
            if tenant is not None:
                session.expunge(tenant)
            return tenant

    @app.get("/auth/token")
    def oci_token(request: Request, service: str = "packsphere", scope: str = ""):
        """Exchange HTTP Basic user credentials for a repository-scoped short-lived OCI Bearer JWT."""
        if service != "packsphere" or (scope and not scope.startswith("repository:")):
            raise HTTPException(400, "Unsupported service or scope")
        if scope:
            try:
                name, actions = scope[len("repository:") :].rsplit(":", 1)
                slug, project = name.split("/", 1)
                allowed = set(actions.split(","))
                if (
                    not allowed
                    or not allowed <= {"pull", "push"}
                    or not re.fullmatch(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", project)
                ):
                    raise ValueError("Invalid action or project")
            except ValueError:
                raise HTTPException(400, "Invalid repository scope") from None
        auth = request.headers.get("authorization", "")
        # Some clients consult the registry-wide challenge even for public pulls.
        # This marker cannot authenticate as a user or pass the private OCI issuer check.
        if (scope and not auth and allowed == {"pull"} and SLUG.fullmatch(slug)
                and (public_tenant := oci_lookup(slug)) is not None
                and public_pull_allowed(store, public_tenant, project)):
            issued = datetime.now(timezone.utc)
            token = jwt.encode(
                {
                    "iss": "packsphere-oci-public", "aud": "packsphere",
                    "iat": issued, "exp": issued + timedelta(minutes=2),
                    "access": [{"type": "repository", "name": name, "actions": ["pull"]}],
                },
                settings.jwt_secret, algorithm="HS256",
            )
            return {"token": token, "access_token": token, "expires_in": 120, "issued_at": issued.isoformat()}
        if not auth.startswith("Basic "):
            raise HTTPException(
                401, "Basic credentials required", headers={"WWW-Authenticate": 'Basic realm="PackSphere"'}
            )
        try:
            username, password = base64.b64decode(auth[6:], validate=True).decode().split(":", 1)
        except (ValueError, UnicodeDecodeError):
            raise HTTPException(401, "Invalid Basic credentials") from None
        with SessionLocal() as session:
            user = session.scalar(select(User).where(User.username == username))
            if not user or not accounts.enabled(session, user.id) or not _verify_password(user.password_hash, password):
                raise HTTPException(401, "Invalid credentials")
            # Registry login has no repository scope. Its token can only answer the version probe.
            grants = []
            if scope:
                tenant = session.scalar(select(Tenant).where(Tenant.slug == slug, live))
                if not tenant:
                    raise HTTPException(403, "Repository access denied")
                member = session.scalar(
                    select(Membership).where(Membership.user_id == user.id, Membership.tenant_id == tenant.id)
                )
                if not user.is_admin and not member:
                    raise HTTPException(403, "Repository access denied")
                if "push" in allowed and not user.is_admin and member.role not in ("owner", "publisher", "maintainer"):
                    raise HTTPException(403, "Push access denied")
                grants.append({"type": "repository", "name": name, "actions": sorted(allowed)})
            issued = datetime.now(timezone.utc)
            claims = {
                "iss": "packsphere-oci",
                "epoch": accounts.epoch(session, user.id),
                "aud": "packsphere",
                "sub": str(user.id),
                "iat": issued,
                "exp": issued + timedelta(minutes=10),
                "access": grants,
            }
            token = jwt.encode(claims, settings.jwt_secret, algorithm="HS256")
            return {"token": token, "access_token": token, "expires_in": 600, "issued_at": issued.isoformat()}

    def registry_user(session, authorization):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Registry token required")
        try:
            data = jwt.decode(
                authorization[7:], settings.jwt_secret, algorithms=["HS256"],
                audience="packsphere", issuer="packsphere-oci", options={"require": ["sub", "exp"]},
            )
        except jwt.PyJWTError:
            raise HTTPException(401, "Invalid OCI Bearer token") from None
        subject = data["sub"]
        if not isinstance(subject, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", subject):
            raise HTTPException(401, "Invalid OCI publisher")
        principal = session.get(User, int(subject))
        if not principal or not accounts.enabled(session, principal.id, data):
            raise HTTPException(401, "Expired registry access")
        return principal, data

    def registry_login(authorization):
        with SessionLocal() as session:
            registry_user(session, authorization)

    def oci_authorize(slug: str, authorization: str | None, publish: bool, project: str | None = None):
        if authorization and authorization.startswith("Bearer ") and not authorization.startswith("Bearer ps_"):
            with SessionLocal() as session:
                principal, data = registry_user(session, authorization)
                actions = {"push"} if publish else {"pull"}
                target = f"{slug}/{project}"
                if not any(
                    a.get("type") == "repository" and a.get("name") == target and actions <= set(a.get("actions", []))
                    for a in data.get("access", [])
                ):
                    raise HTTPException(403, "Insufficient OCI scope")
                access(session, slug, principal, write=publish)
                return authenticated(principal.id)
        with SessionLocal() as session:
            return service_principal(slug, authorization, session, need_publish=publish)[1]

    def oci_ui_access(slug, authorization, write):
        with SessionLocal() as session:
            principal = current_user(authorization, session)
            access(session, slug, principal, write)
            return principal.id

    def resolve_oci_catalog(authorization):
        if not authorization or not authorization.startswith("Bearer ps_"):
            raise HTTPException(401, "Tenant service token required for catalog")
        with SessionLocal() as session:
            key = hashlib.sha256(authorization[7:].encode()).hexdigest()
            slug = session.scalar(select(Tenant.slug).join(ApiCredential).where(ApiCredential.digest == key, live))
            if not slug:
                raise HTTPException(401, "Invalid service token")
            service_principal(slug, authorization, session)
            return slug

    @app.exception_handler(HTTPException)
    async def registry_auth_challenge(request: Request, exc: HTTPException):
        # OCI clients discover a short-lived token endpoint from a 401 challenge.
        # Do not turn 403 (insufficient scope) into a challenge or expose other routes.
        headers = dict(exc.headers or {})
        if request.url.path.startswith("/v2/") and exc.status_code == 401:
            path = request.url.path.split("/")
            if len(path) >= 4 and path[2] and path[3]:
                repo = f"{path[2]}/{path[3]}"
                method = request.method.upper()
                # Even a status query on a resumable upload requires publisher access.
                upload = path[4:6] == ["blobs", "uploads"]
                action = "push,pull" if upload or method in ("POST", "PATCH", "PUT", "DELETE") else "pull"
                realm = settings.public_base_url.rstrip("/") + "/auth/token"
                headers["WWW-Authenticate"] = (
                    f'Bearer realm="{realm}",service="packsphere",scope="repository:{repo}:{action}"'
                )
                headers["Docker-Distribution-API-Version"] = "registry/2.0"
        body = {"detail": exc.detail}
        if request.url.path.startswith("/v2/") and 400 <= exc.status_code < 500:
            code = {
                401: "UNAUTHORIZED", 403: "DENIED", 405: "UNSUPPORTED", 413: "SIZE_INVALID",
                415: "UNSUPPORTED", 416: "BLOB_UPLOAD_INVALID", 429: "TOOMANYREQUESTS",
            }.get(exc.status_code)
            if code is None:
                path = request.url.path
                if exc.status_code == 404:
                    if exc.detail == "Repository not found":
                        code = "NAME_UNKNOWN"
                    elif "/manifests/" in path:
                        code = "MANIFEST_UNKNOWN"
                    elif "/blobs/uploads/" in path:
                        code = "BLOB_UPLOAD_UNKNOWN"
                    else:
                        code = "BLOB_UNKNOWN"
                elif exc.detail == "Referenced content is missing":
                    code = "MANIFEST_BLOB_UNKNOWN"
                elif "digest" in str(exc.detail).lower() or exc.detail == "Invalid reference":
                    code = "DIGEST_INVALID"
                elif "/manifests/" in path:
                    code = "MANIFEST_INVALID"
                elif "/blobs/" in path:
                    code = "BLOB_UPLOAD_INVALID"
                else:
                    code = "NAME_INVALID"
            body["errors"] = [{"code": code, "message": str(exc.detail)}]
        return JSONResponse(status_code=exc.status_code, content=body, headers=headers)

    @contextmanager
    def oci_publication(tenant, project, digest, size, key, target, uploader_id):
        # OCI blobs remain POSIX-backed even when generic artifacts use S3.
        try:
            with publish_blob(SessionLocal, store, tenant.id, project, digest, size, key, target, uploader_id):
                yield
        except ReservationError as exc:
            raise HTTPException(413, str(exc)) from exc

    def _current_upload_limit():
        with SessionLocal() as limit_db:
            return limits(limit_db)["max_upload_bytes"]

    def oci_download_meter(tenant, project: str, digest: str, transferred: int):
        # Each request is a distinct transfer. OCI HEAD is excluded by the router.
        # Socket delivery cannot be guaranteed by a Python streaming iterator.
        with SessionLocal.begin() as meter_db:
            meter_usage(meter_db, tenant.id, "oci-download:" + uuid.uuid4().hex, "download_bytes", transferred)

    app.include_router(
        oci_router(
            store,
            oci_lookup,
            oci_authorize,
            settings.max_upload_bytes,
            blob_publication=oci_publication,
            max_bytes_provider=lambda: _current_upload_limit(),
            download_meter=oci_download_meter,
            session_factory=SessionLocal,
            ui_access=oci_ui_access,
            catalog_access=resolve_oci_catalog,
            challenge_realm=settings.public_base_url.rstrip("/") + "/auth/token",
            verify_login=registry_login,
            **recovery_fence_kwargs,
        )
    )

    @app.get("/api/tenants/{slug}/members")
    def list_members(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user)
        rows = db.execute(
            select(User.id, User.username, Membership.role)
            .join(Membership, Membership.user_id == User.id)
            .where(Membership.tenant_id == tenant.id)
        ).all()
        return [{"user_id": uid, "username": name, "role": role} for uid, name, role in rows]

    @app.get("/api/tenants")
    def tenants(user: User = Depends(current_user), db: Session = Depends(db_dep)):
        if user.is_admin:
            rows = db.scalars(select(Tenant).where(live)).all()
        else:
            rows = db.scalars(select(Tenant).join(Membership).where(Membership.user_id == user.id, live)).all()
        return [{"slug": t.slug, "quota_bytes": t.quota_bytes} for t in rows]

    @app.post("/api/tenants/{slug}/artifacts/{name}", status_code=201)
    async def upload(
        slug: str,
        name: str,
        file: UploadFile = File(...),
        visibility: str = "private",
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, True)
        if not name or name in (".", "..") or "/" in name or "\\" in name or len(name) > 250:
            raise HTTPException(422, "Invalid artifact name")
        if visibility not in ("public", "private"):
            raise HTTPException(422, "Invalid visibility")
        if db.scalar(select(Artifact.id).where(Artifact.tenant_id == tenant.id, Artifact.name == name)):
            raise HTTPException(409, "Artifact already exists")
        with artifact_writer(db) as verify_fence:
            target = store / str(tenant.id)
            target.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target, prefix=".incoming-")
            size = 0
            digest = hashlib.sha256()
            try:
                with os.fdopen(fd, "wb") as output:
                    while chunk := await file.read(1024 * 1024):
                        size += len(chunk)
                        if size > limits(db)["max_upload_bytes"]:
                            raise HTTPException(413, "Upload exceeds server limit")
                        output.write(chunk)
                        digest.update(chunk)
                    output.flush()
                    os.fsync(output.fileno())
                if size == 0:
                    raise HTTPException(422, "Empty file")
                sha = digest.hexdigest()
                publication_id, reservation = admit_artifact(db, tenant.id, user.id, name, sha, size)
                verify_fence()
                artifact_store.put(tenant.id, sha, Path(tmp))
                item = Artifact(
                    tenant_id=tenant.id, name=name, sha256=sha, size=size, visibility=visibility, uploader_id=user.id
                )
                db.add(item)
                db.flush()
                account_artifact_upload(db, item)
                transition(db, reservation.id, tenant.id, "committed")
                if publication_id:
                    publication_state(db, tenant.id, publication_id, "stored")
                    publication_state(db, tenant.id, publication_id, "committed")
                audit_service.append_in_business_transaction(
                    db,
                    actor_id=user.id,
                    tenant_id=tenant.id,
                    action="tenant.artifact.upload",
                    resource="/api/tenants/{slug}/artifacts/{name}",
                    method="POST",
                    status_code=201,
                )
                verify_fence()
                db.commit()
                return {"name": name, "sha256": sha, "size": size, "visibility": visibility}
            except Exception:
                db.rollback()
                raise
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)

    @app.get("/api/tenants/{slug}/artifacts")
    def list_artifacts(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user)
        return [
            {"name": a.name, "size": a.size, "sha256": a.sha256, "visibility": a.visibility}
            for a in db.scalars(select(Artifact).where(Artifact.tenant_id == tenant.id))
        ]

    @app.api_route("/files/{slug}/{name}", methods=["GET", "HEAD"])
    def download(
        slug: str,
        name: str,
        request: Request,
        authorization: str | None = Header(default=None),
        db: Session = Depends(db_dep),
    ):
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        if not tenant:
            raise HTTPException(404, "Not found")
        item = db.scalar(select(Artifact).where(Artifact.tenant_id == tenant.id, Artifact.name == name))
        if not item:
            raise HTTPException(404, "Not found")
        if item.visibility != "public":
            person = current_user(authorization, db)
            access(db, slug, person)
        from urllib.parse import quote

        tenant_id, digest = tenant.id, item.sha256
        return download_response(
            request,
            lambda: artifact_store.materialize(tenant_id, digest),
            item.size,
            ledger_meter(SessionLocal, tenant_id, "artifact-download"),
            headers={"ETag": f'"{digest}"', "Content-Disposition": "attachment; filename*=UTF-8''" + quote(name)},
        )

    @app.post("/api/tenants/{slug}/publish", status_code=201)
    def publish_repository(
        slug: str, data: PublishRequest, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user, True)
        if not all(SAFE.fullmatch(x) for x in (data.project, data.channel, data.distribution)):
            raise HTTPException(422, "Invalid repository identifier")
        if len(data.artifact_names) > 100 or not data.artifact_names:
            raise HTTPException(422, "Invalid artifact list")
        artifacts = []
        for name in data.artifact_names:
            item = db.scalar(select(Artifact).where(Artifact.tenant_id == tenant.id, Artifact.name == name))
            if not item:
                raise HTTPException(404, f"Artifact unavailable: {name}")
            if item.visibility != "public":
                raise HTTPException(422, "Only public artifacts may be published")
            artifacts.append((name, item.sha256))
        try:
            with immediate(SessionLocal, settings.max_concurrent_jobs, "publish", user.id), ExitStack() as stack:
                paths = [
                    (name, stack.enter_context(artifact_store.materialize(tenant.id, digest)))
                    for name, digest in artifacts
                ]
                result = publish(
                    store,
                    tenant.id,
                    data.project,
                    data.kind,
                    data.channel,
                    data.distribution,
                    paths,
                    data.gpg_fingerprint,
                    meter=PublishMeter(db, tenant.id, lambda result: account_repository_publish(db, tenant.id, result)),
                    **recovery_fence_kwargs,
                )
                return result
        except (PublishError, StorageError) as exc:
            raise HTTPException(422, str(exc)) from exc

    def metered_repository_file(target, tenant_id: int, request: Request, *, immutable=False, extra_headers=None):
        headers = dict(extra_headers or {})
        if immutable:
            headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return download_response(
            request, target, target.stat().st_size, ledger_meter(SessionLocal, tenant_id, "repo-download"), headers=headers
        )

    @app.api_route(
        "/repositories/{slug}/{project}/{kind}/{channel}/{distribution}/{path:path}", methods=["GET", "HEAD"]
    )
    def repository_download(
        slug: str,
        project: str,
        kind: str,
        channel: str,
        distribution: str,
        path: str,
        request: Request,
        db: Session = Depends(db_dep),
    ):
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        if not tenant:
            raise HTTPException(404, "Not found")
        try:
            target = resolve(store, tenant.id, project, kind, channel, distribution, path)
        except (FileNotFoundError, OSError):
            raise HTTPException(404, "Not found") from None
        return metered_repository_file(target, tenant.id, request)

    @app.post("/api/tenants/{slug}/repositories/{project}/{kind}/{channel}/{distribution}/rollback/{generation}")
    def rollback_repository(
        slug: str,
        project: str,
        kind: str,
        channel: str,
        distribution: str,
        generation: str,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, True)
        try:
            with immediate(SessionLocal, settings.max_concurrent_jobs, "rollback", user.id):
                return rollback(
                    store, tenant.id, project, kind, channel, distribution, generation,
                    meter=PublishMeter(db, tenant.id), **recovery_fence_kwargs,
                )
        except PublishError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.api_route(
        "/snapshots/{slug}/{project}/{kind}/{channel}/{distribution}/{generation}/{path:path}", methods=["GET", "HEAD"]
    )
    def immutable_repository_file(
        slug: str,
        project: str,
        kind: str,
        channel: str,
        distribution: str,
        generation: str,
        path: str,
        request: Request,
        db: Session = Depends(db_dep),
    ):
        tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
        if not tenant:
            raise HTTPException(404, "Not found")
        try:
            target = resolve_generation(store, tenant.id, project, kind, channel, distribution, generation, path)
        except (FileNotFoundError, OSError):
            raise HTTPException(404, "Not found") from None
        return metered_repository_file(target, tenant.id, request, immutable=True)

    @app.get("/api/tenants/{slug}/events")
    def events(slug: str, limit: int = 50, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user)
        if limit < 1 or limit > 200:
            raise HTTPException(422, "Limit must be 1..200")
        history = upload_events(tenant.id)
        rows = db.execute(select(history).order_by(history.c.created_at.desc(), history.c.id.desc()).limit(limit))
        return [
            {"id": a.id, "kind": a.kind, "bytes": a.bytes, "reference": a.reference, "created_at": a.created_at}
            for a in rows
        ]

    @app.get("/api/tenants/{slug}/repositories/{project}/{kind}/{channel}/{distribution}/generations")
    def generations(
        slug: str,
        project: str,
        kind: str,
        channel: str,
        distribution: str,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user)
        if any(not SAFE.fullmatch(x) for x in (project, kind, channel, distribution)) or kind not in ("apt", "rpm"):
            raise HTTPException(422, "Invalid repository coordinates")
        base = store / "repositories" / str(tenant.id) / project / kind / channel / distribution
        current = (base / "CURRENT").read_text().strip() if (base / "CURRENT").is_file() else None
        root = base / "generations"
        return {
            "current": current,
            "generations": [
                x.name for x in sorted(root.iterdir()) if x.is_dir() and re.fullmatch(r"[a-f0-9]{32}", x.name)
            ]
            if root.is_dir()
            else [],
        }

    class LedgerInput(BaseModel):
        event_key: str
        kind: str
        quantity: int
        unit: str = "bytes"

    @app.post("/api/tenants/{slug}/ledger", status_code=201)
    def record_usage_event(
        slug: str, data: LedgerInput, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user, write=True)
        if not (1 <= len(data.event_key) <= 143) or not re.fullmatch(r"[A-Za-z0-9_.:-]+", data.event_key):
            raise HTTPException(422, "Invalid event key")
        if data.event_key.startswith((
            "oci-upload:", "oci-upload-v2:", "artifact-upload:", "repository-publish:", "storage-hour:",
            "artifact-download:", "oci-download:", "repo-download:", "dav-download:", "sftp-download:",
        )):
            raise HTTPException(422, "Server-managed event key")
        if data.kind not in ("upload_bytes", "download_bytes", "storage_byte_hours", "publish_jobs"):
            raise HTTPException(422, "Unsupported metric")
        if (
            data.quantity < 0
            or data.unit
            != {
                "upload_bytes": "bytes",
                "download_bytes": "bytes",
                "storage_byte_hours": "byte_hours",
                "publish_jobs": "jobs",
            }[data.kind]
        ):
            raise HTTPException(422, "Invalid quantity or unit")
        existing = db.scalar(select(LedgerEvent).where(LedgerEvent.event_key == data.event_key))
        if existing:
            if (existing.tenant_id, existing.kind, existing.quantity, existing.unit) != (
                tenant.id,
                data.kind,
                data.quantity,
                data.unit,
            ):
                raise HTTPException(409, "Event key collision")
            from .outbox import validate_usage_event

            paired = db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == "ledger:" + data.event_key))
            if paired is None or paired.tenant_id != tenant.id:
                raise HTTPException(409, "Ledger/outbox pair inconsistent")
            try:
                validate_usage_event(db, paired)
            except (ValueError, TypeError, KeyError):
                raise HTTPException(409, "Ledger/outbox pair invalid") from None
            return {"id": existing.id, "idempotent": True}
        entry = LedgerEvent(
            tenant_id=tenant.id, event_key=data.event_key, kind=data.kind, quantity=data.quantity, unit=data.unit
        )
        db.add(entry)
        db.add(
            OutboxEvent(
                tenant_id=tenant.id,
                event_key="ledger:" + data.event_key,
                event_type="usage.recorded",
                payload=__import__("json").dumps(
                    {"kind": data.kind, "quantity": data.quantity, "unit": data.unit, "event_key": data.event_key}
                ),
            )
        )
        try:
            # Ledger, delivery outbox and business audit commit atomically.
            audit_service.append_in_business_transaction(
                db,
                actor_id=user.id,
                tenant_id=tenant.id,
                action="tenant.ledger.record",
                resource="/api/tenants/{slug}/ledger",
                method="POST",
                status_code=201,
            )
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Concurrent event key collision") from None
        except Exception:
            db.rollback()
            raise
        db.refresh(entry)
        return {"id": entry.id, "idempotent": False}

    @app.get("/api/tenants/{slug}/ledger")
    def list_ledger(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user)
        rows = db.scalars(
            select(LedgerEvent).where(LedgerEvent.tenant_id == tenant.id).order_by(LedgerEvent.id.desc()).limit(200)
        ).all()
        return [{"event_key": e.event_key, "kind": e.kind, "quantity": e.quantity, "unit": e.unit} for e in rows]

    @app.get("/api/billing/plans")
    def billing_plans():
        return {"plans": RATE_CARDS, "status": "simulation", "currency": "EUR"}

    @app.get("/api/tenants/{slug}/billing/estimate")
    def billing_estimate(
        slug: str, plan: str = "community", user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        tenant = access(db, slug, user)
        if plan not in RATE_CARDS:
            raise HTTPException(422, "Unknown billing plan")
        return quote(db, tenant.id, plan=plan)

    @app.get("/api/tenants/{slug}/billing/preview")
    def billing_preview(
        slug: str,
        start: datetime,
        end: datetime,
        plan: str = "community",
        tax_rate: str = "0",
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user)
        try:
            return billing_draft(db, tenant.id, slug=slug, plan=plan, start=start, end=end, tax_rate=tax_rate)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/tenants/{slug}/billing/drafts", status_code=201)
    def billing_save_draft(
        slug: str,
        start: datetime,
        end: datetime,
        plan: str = "community",
        tax_rate: str = "0",
        idempotency_key: str = Header(..., alias="Idempotency-Key"),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user, write=True)
        try:
            result, created = save_billing_draft(
                db, tenant.id, slug=slug, plan=plan, start=start, end=end, tax_rate=tax_rate, key=idempotency_key
            )
            return {**result, "created": created}
        except ValueError as exc:
            raise HTTPException(409 if "reused" in str(exc) else 422, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/drafts")
    def billing_list_drafts(
        slug: str,
        after_id: int = 0,
        through_id: int | None = None,
        limit: int = 100,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        tenant = access(db, slug, user)
        try:
            return list_billing_drafts(db, tenant.id, after_id=after_id, through_id=through_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(409 if "integrity" in str(exc) else 422, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/drafts/{draft_id}")
    def billing_get_draft(slug: str, draft_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user)
        try:
            result = get_billing_draft(db, tenant.id, draft_id)
        except ValueError as exc:
            raise HTTPException(409 if "integrity" in str(exc) else 422, str(exc)) from exc
        if result is None:
            raise HTTPException(404, "Draft not found")
        return result

    @app.get("/api/tenants/{slug}/billing/reconciliation")
    def billing_reconciliation(
        slug: str,
        after_id: int = 0,
        limit: int = 100,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_reconciliation import reconcile

        tenant = access(db, slug, user)
        try:
            return reconcile(db, tenant.id, after_id=after_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(409 if "integrity" in str(exc) else 422, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/statement.csv")
    def billing_statement_csv(
        slug: str, through_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from fastapi import Response
        from .billing_statement import statement

        tenant = access(db, slug, user)
        try:
            exported = statement(db, tenant.id, through_id=through_id)
        except ValueError as exc:
            raise HTTPException(409 if "integrity" in str(exc) else 422, str(exc)) from exc
        return Response(
            content=exported["data"],
            media_type="text/csv; charset=utf-8",
            headers={
                "X-Content-SHA256": exported["sha256"],
                "X-Billing-Watermark": str(exported["through_id"]),
                "X-Billing-Row-Count": str(exported["count"]),
                "Content-Disposition": 'attachment; filename="packsphere-billing-statement.csv"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/tenants/{slug}/billing/drafts/{draft_id}/review")
    def billing_review_history(
        slug: str, draft_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from .billing_review import history

        tenant = access(db, slug, user)
        try:
            return history(db, tenant.id, draft_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/tenants/{slug}/billing/drafts/{draft_id}/review")
    def billing_review_transition(
        slug: str,
        draft_id: int,
        action: str,
        expected_sha256: str = Header(..., alias="If-Match-Digest"),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_review import transition

        tenant = access(db, slug, user, write=True)
        try:
            return transition(db, tenant.id, draft_id, action=action, actor_id=user.id, expected_sha256=expected_sha256)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/receipts/ledger")
    def billing_receipt_ledger(
        slug: str,
        after_id: int = 0,
        through_id: int | None = None,
        limit: int = 100,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_receipt_ledger import page

        tenant = access(db, slug, user)
        try:
            return page(db, tenant.id, after_id=after_id, through_id=through_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/drafts/{draft_id}/receipts")
    def billing_receipt_reconciliation(
        slug: str, draft_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from .billing_receipts import reconcile

        tenant = access(db, slug, user)
        try:
            return reconcile(db, tenant.id, draft_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/tenants/{slug}/billing/drafts/{draft_id}/receipts")
    def billing_register_external_receipt(
        slug: str,
        draft_id: int,
        reference: str,
        amount_minor: int,
        currency: str = "EUR",
        source: str = "external",
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_receipts import record

        tenant = access(db, slug, user, write=True)
        try:
            return record(
                db,
                tenant.id,
                draft_id,
                actor_id=user.id,
                reference=reference,
                amount_minor=amount_minor,
                currency=currency,
                source=source,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/tenants/{slug}/billing/drafts/{draft_id}/receipts/batch/preview")
    def billing_preview_receipts_batch(
        slug: str,
        draft_id: int,
        entries: list[dict],
        expected_review_sha256: str = Header(..., alias="If-Match-Digest"),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_receipts import preview_batch

        tenant = access(db, slug, user, write=True)
        try:
            return preview_batch(
                db,
                tenant.id,
                draft_id,
                actor_id=user.id,
                entries=entries,
                expected_review_sha256=expected_review_sha256,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/tenants/{slug}/billing/drafts/{draft_id}/receipts/batch")
    def billing_register_external_receipts_batch(
        slug: str,
        draft_id: int,
        entries: list[dict],
        expected_review_sha256: str = Header(..., alias="If-Match-Digest"),
        expected_preview_sha256: str | None = Header(None, alias="If-Match-Preview"),
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_receipts import record_batch

        tenant = access(db, slug, user, write=True)
        try:
            return record_batch(
                db,
                tenant.id,
                draft_id,
                actor_id=user.id,
                entries=entries,
                expected_review_sha256=expected_review_sha256,
                expected_preview_sha256=expected_preview_sha256,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/drafts/{draft_id}/settlement")
    def billing_administrative_settlement(
        slug: str, draft_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from .billing_settlement import settlement

        tenant = access(db, slug, user)
        try:
            return settlement(db, tenant.id, draft_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/portfolio")
    def billing_portfolio_report(
        slug: str,
        after_id: int = 0,
        through_id: int | None = None,
        limit: int = 100,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_portfolio import portfolio

        tenant = access(db, slug, user)
        try:
            return portfolio(db, tenant.id, after_id=after_id, through_id=through_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/portfolio/snapshot")
    def billing_portfolio_snapshot_report(
        slug: str,
        through_id: int | None = None,
        page_size: int = 100,
        max_records: int = 10000,
        include_evidence: bool = False,
        user: User = Depends(current_user),
        db: Session = Depends(db_dep),
    ):
        from .billing_portfolio import portfolio_snapshot

        tenant = access(db, slug, user)
        try:
            return portfolio_snapshot(
                db,
                tenant.id,
                through_id=through_id,
                page_size=page_size,
                max_records=max_records,
                include_evidence=include_evidence,
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/tenants/{slug}/billing/drafts/{draft_id}/fatturapa.xml")
    def invoice_xml(
        slug: str, draft_id: int, data: fatturapa.Invoice,
        expected: str = Header(..., alias="If-Match-Digest"),
        user: User = Depends(current_user), db: Session = Depends(db_dep),
    ):
        from decimal import DecimalException
        from fastapi import Response
        from .billing_document import build_document

        require_admin(user)
        tenant = access(db, slug, user, write=True)
        try:
            reviewed = build_document(db, tenant.id, draft_id)["data"]
            if reviewed["review_head_sha256"] != expected:
                raise HTTPException(412, "Review changed")
            content = fatturapa.render(reviewed["document"], data)
        except LookupError:
            raise HTTPException(404, "Draft unavailable") from None
        except (ValueError, DecimalException):
            raise HTTPException(409, "Reviewed taxable draft required") from None
        return Response(content, media_type="application/xml", headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="IT{data.seller.vat}_{data.sequence}.xml"',
            "X-Content-SHA256": hashlib.sha256(content).hexdigest(),
            "X-Submission-Status": "not-submitted",
        })

    @app.get("/api/tenants/{slug}/billing/drafts/{draft_id}/document.json")
    def billing_administrative_document(
        slug: str, draft_id: int, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from fastapi import Response
        from .billing_document import build_document, export_json

        tenant = access(db, slug, user)
        try:
            document = build_document(db, tenant.id, draft_id)
            content = export_json(db, tenant.id, draft_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return Response(
            content=content,
            media_type="application/json",
            headers={
                "X-Content-SHA256": hashlib.sha256(content).hexdigest(),
                "X-Document-SHA256": document["sha256"],
                "Cache-Control": "no-store",
                "Content-Disposition": 'attachment; filename="packsphere-administrative-statement.json"',
            },
        )

    @app.get("/api/tenants/{slug}/billing/audit")
    def billing_audit_report(
        slug: str, through_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from .billing_audit import audit_snapshot

        tenant = access(db, slug, user)
        try:
            return audit_snapshot(db, tenant.id, through_id=through_id)
        except ValueError as exc:
            raise HTTPException(409 if "integrity" in str(exc) or "transition" in str(exc) else 422, str(exc)) from exc

    @app.get("/api/tenants/{slug}/billing/audit.csv")
    def billing_audit_export(
        slug: str, through_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(db_dep)
    ):
        from fastapi import Response
        from .billing_audit import audit_snapshot, audit_csv

        tenant = access(db, slug, user)
        try:
            exported = audit_csv(audit_snapshot(db, tenant.id, through_id=through_id))
        except ValueError as exc:
            raise HTTPException(409 if "integrity" in str(exc) or "transition" in str(exc) else 422, str(exc)) from exc
        return Response(
            content=exported["data"],
            media_type="text/csv; charset=utf-8",
            headers={
                "X-Content-SHA256": exported["sha256"],
                "X-Billing-Watermark": str(exported["through_id"]),
                "X-Billing-Row-Count": str(exported["count"]),
                "Cache-Control": "no-store",
                "Content-Disposition": 'attachment; filename="packsphere-billing-audit.csv"',
            },
        )

    @app.get("/api/tenants/{slug}/usage")
    def usage(slug: str, user: User = Depends(current_user), db: Session = Depends(db_dep)):
        tenant = access(db, slug, user)
        lock_tenant(db, tenant.id)
        breakdown = storage_breakdown(db, store, tenant.id)
        history = upload_events(tenant.id)
        uploads = db.scalar(select(func.sum(history.c.bytes)).where(history.c.kind == "upload_bytes")) or 0
        ledger_totals = db.execute(
            select(LedgerEvent.kind, func.sum(LedgerEvent.quantity))
            .where(LedgerEvent.tenant_id == tenant.id)
            .group_by(LedgerEvent.kind)
        ).all()
        return {
            "storage_bytes": sum(breakdown.values()),
            "storage_breakdown": breakdown,
            "upload_bytes": int(uploads),
            "quota_bytes": tenant.quota_bytes,
            "billing_enabled": False,
            "ledger_totals": {kind: int(total) for kind, total in ledger_totals},
        }

    # Count bytes after audit buffering and inside the optional capture barrier.
    app.add_middleware(DownloadMetering)
    if recovery_fence_resource:
        from .http_fencing import CaptureBarrier
        app.add_middleware(CaptureBarrier, engine=engine, resource=recovery_fence_resource)
    return app
