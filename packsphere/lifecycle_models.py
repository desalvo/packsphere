"""Lifecycle rows retained separately from active artifacts and memberships."""

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Index, Integer, String

from .model_base import Base


class ArtifactTrash(Base):
    __tablename__ = "artifact_trash"
    id = Column(String(32), primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    uploader_id = Column(Integer, ForeignKey("users.id"))
    name = Column(String(250), nullable=False)
    sha256 = Column(String(64), nullable=False)
    size = Column(BigInteger, nullable=False)
    visibility = Column(String(10), nullable=False)
    reason = Column(String(16), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=False)
    purge_after = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (
        Index("ix_artifact_trash_expiry", "tenant_id", "purge_after"),
        Index("ix_artifact_trash_object", "tenant_id", "sha256"),
    )


class RetiredTenant(Base):
    __tablename__ = "retired_tenants"
    tenant_id = Column(Integer, ForeignKey("tenants.id"), primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    retired_at = Column(DateTime(timezone=True), nullable=False)
