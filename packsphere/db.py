from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    DateTime,
    UniqueConstraint,
    BigInteger,
)
from sqlalchemy.orm import sessionmaker
from sqlalchemy.sql import func
from .config import Settings

from .model_base import Base
from .lifecycle_models import ArtifactTrash as ArtifactTrash, RetiredTenant as RetiredTenant


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(128), unique=True, nullable=False)
    password_hash = Column(String(300), nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    quota_bytes = Column(BigInteger, nullable=True)  # None = unlimited (administrator default)


class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(Integer, primary_key=True)
    slug = Column(String(100), unique=True, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    quota_bytes = Column(BigInteger, nullable=True)


class Membership(Base):
    __tablename__ = "memberships"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(String(25), nullable=False)
    __table_args__ = (UniqueConstraint("tenant_id", "user_id"),)


class Artifact(Base):
    __tablename__ = "artifacts"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    uploader_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    name = Column(String(250), nullable=False)
    sha256 = Column(String(64), nullable=False)
    size = Column(BigInteger, nullable=False)
    visibility = Column(String(10), default="private", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("tenant_id", "name"), {"sqlite_autoincrement": True})


class Usage(Base):
    __tablename__ = "usage_events"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    kind = Column(String(32), nullable=False)
    bytes = Column(BigInteger, nullable=False)
    reference = Column(String(120), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


def make_engine(settings: Settings):
    kw = {"connect_args": {"check_same_thread": False}} if settings.database_url.startswith("sqlite") else {}
    return create_engine(settings.database_url, pool_pre_ping=True, **kw)


def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


class ApiCredential(Base):
    __tablename__ = "api_credentials"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    label = Column(String(100), nullable=False)
    digest = Column(String(64), unique=True, nullable=False)
    scope = Column(String(20), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class LedgerEvent(Base):
    __tablename__ = "ledger_events"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    event_key = Column(String(150), unique=True, nullable=False)
    kind = Column(String(32), nullable=False)
    quantity = Column(BigInteger, nullable=False)
    unit = Column(String(32), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    event_key = Column(String(150), unique=True, nullable=False)
    event_type = Column(String(80), nullable=False)
    payload = Column(String(2000), nullable=False)
    delivered = Column(Boolean, default=False, nullable=False)
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    next_attempt_at = Column(DateTime(timezone=True), nullable=True)
    dead_letter = Column(Boolean, nullable=False, default=False, server_default="false")
    last_error = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class DavCredential(Base):
    __tablename__ = "dav_credentials"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    digest = Column(String(64), unique=True, nullable=False)
    label = Column(String(100), nullable=False)
    tenants = Column(String(2000), nullable=False)
    projects = Column(String(2000), nullable=False, default="[]")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class BackupRecord(Base):
    __tablename__ = "backup_records"
    id = Column(Integer, primary_key=True)
    filename = Column(String(160), unique=True, nullable=False)
    backend = Column(String(20), nullable=False)
    sha256 = Column(String(64), nullable=False)
    size = Column(BigInteger, nullable=False)
    state = Column(String(24), nullable=False, default="ready")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    replicated = Column(Boolean, nullable=False, default=False)


class ServerOption(Base):
    __tablename__ = "server_options"
    key = Column(String(100), primary_key=True)
    value = Column(BigInteger, nullable=False)


class GlobalJob(Base):
    __tablename__ = "global_jobs"
    id = Column(Integer, primary_key=True)
    kind = Column(String(80), nullable=False)
    payload = Column(String(65536), nullable=False)
    status = Column(String(20), default="queued", nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    lease_until = Column(DateTime(timezone=True), nullable=True)
    attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(String(500), nullable=True)
    lease_token = Column(String(64), nullable=True)


class StorageReservation(Base):
    """Durable, expiring admission records shared by storage clients."""

    __tablename__ = "storage_reservations"
    id = Column(String(36), primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    idempotency_key = Column(String(128), nullable=False)
    bytes_reserved = Column(BigInteger, nullable=False)
    state = Column(String(16), nullable=False, default="reserved")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key", name="uq_storage_reservation_idempotency"),)


class AuditRecord(Base):
    """Append-only security and administration event (no token or request body)."""

    __tablename__ = "audit_records"
    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    action = Column(String(80), nullable=False, index=True)
    resource = Column(String(300), nullable=False)
    method = Column(String(10), nullable=False)
    status_code = Column(Integer, nullable=False)
    outcome = Column(String(12), nullable=False, index=True)
    ip_address = Column(String(80), nullable=True)
    request_id = Column(String(36), nullable=False, unique=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False, index=True)


class PublicationIntent(Base):
    """Durable pre-write journal for crash-safe publication workflows."""

    __tablename__ = "publication_intents"
    id = Column(String(36), primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    operation_key = Column(String(128), nullable=False)
    repository = Column(String(255), nullable=True)
    digest = Column(String(64), nullable=False)
    size = Column(BigInteger, nullable=False)
    state = Column(String(16), nullable=False, default="prepared")
    updated_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (UniqueConstraint("tenant_id", "operation_key", name="uq_publication_intent_key"),)


class BillingDraftRecord(Base):
    """Immutable, non-fiscal administrative snapshot; never a payable invoice."""

    __tablename__ = "billing_draft_records"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    idempotency_key = Column(String(120), nullable=False)
    request_sha256 = Column(String(64), nullable=False)
    document_sha256 = Column(String(64), nullable=False)
    payload_json = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key", name="uq_billing_draft_tenant_key"),)


class BillingReviewEvent(Base):
    """Append-only non-fiscal review decisions; does not issue or collect invoices."""

    __tablename__ = "billing_review_events"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    draft_id = Column(Integer, ForeignKey("billing_draft_records.id"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(16), nullable=False)
    previous_sha256 = Column(String(64), nullable=False)
    sha256 = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("draft_id", "previous_sha256", name="uq_billing_review_parent"),)


class BillingReceiptEvidence(Base):
    """Operator-entered external receipt reference, not payment processing or fiscal evidence."""

    __tablename__ = "billing_receipt_evidence"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    draft_id = Column(Integer, ForeignKey("billing_draft_records.id"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reference = Column(String(160), nullable=False)
    amount_minor = Column(BigInteger, nullable=False)
    currency = Column(String(3), nullable=False)
    source = Column(String(40), nullable=False)
    review_sha256 = Column(String(64), nullable=False)
    evidence_sha256 = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("tenant_id", "source", "reference", name="uq_billing_external_reference"),)


class OCIUploadOwner(Base):
    """One durable uploader per tenant, repository and digest, including crash recovery."""

    __tablename__ = "oci_upload_owners"
    event_key = Column(String(143), primary_key=True)
    intent_id = Column(String(36), ForeignKey("publication_intents.id"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)


class PendingRepositoryPublish(Base):
    """At most one unresolved APT/RPM pointer swap per repository."""

    __tablename__ = "pending_repository_publishes"
    generation = Column(String(32), primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    coordinates = Column(String(256), nullable=False)
    previous = Column(String(32), nullable=True)
    __table_args__ = (UniqueConstraint("tenant_id", "coordinates"),)


class StorageClock(Base):
    """First unbilled full hour and the integral remainder in byte-microseconds."""

    __tablename__ = "storage_clocks"
    tenant_id = Column(Integer, ForeignKey("tenants.id"), primary_key=True)
    next_hour = Column(DateTime(timezone=True), nullable=False)
    byte_count = Column(BigInteger, nullable=False)
    remainder = Column(BigInteger, nullable=False)


class StorageDelta(Base):
    """Unintegrated occupancy changes, committed with their upload ledger entries."""

    __tablename__ = "storage_deltas"
    event_key = Column(String(143), primary_key=True)
    tenant_id = Column(Integer, ForeignKey("storage_clocks.tenant_id"), nullable=False, index=True)
    observed_at = Column(DateTime(timezone=True), nullable=False)
    byte_count = Column(BigInteger, nullable=False)


class AccountState(Base):
    """No row means an enabled legacy account with session generation zero."""

    __tablename__ = "account_states"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    epoch = Column(BigInteger, nullable=False, default=0)
    active = Column(Boolean, nullable=False, default=True)
    deleted = Column(Boolean, nullable=False, default=False)


class SFTPMount(Base):
    """Existing DAV credentials never grant SFTP access."""

    __tablename__ = "sftp_mounts"
    credential_id = Column(Integer, ForeignKey("dav_credentials.id", ondelete="CASCADE"), primary_key=True)


class SandboxEvent(Base):
    """Only simulated provider events. Unrelated to usage, payouts or tax records."""
    __tablename__ = "sandbox_events"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    subscription_id = Column(String(32), nullable=False)
    request_id = Column(String(80), nullable=False)
    sequence = Column(Integer, nullable=False)
    event_key = Column(String(68), nullable=False, unique=True)
    payload = Column(String(2048), nullable=False)
    status = Column(String(16), nullable=False)
    cycles = Column(Integer, nullable=False)
    paid_cents = Column(BigInteger, nullable=False)
    invoice_status = Column(String(16), nullable=False)
    received_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (
        UniqueConstraint("tenant_id", "request_id"),
        UniqueConstraint("tenant_id", "subscription_id", "sequence"),
    )
