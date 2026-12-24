from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


def _reject_example(value: str) -> None:
    normalized = value.strip().casefold().replace("_", "-")
    if not normalized or normalized.startswith(("change-this-", "replace-with-")):
        raise ValueError("Blank or example credential. Configure a private value before starting.")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PACKSPHERE_", extra="ignore", hide_input_in_errors=True)
    database_url: str = "sqlite:///./packsphere.db"
    storage_root: str = "./storage"
    jwt_secret: str = ""
    sandbox_webhook_secret: str = ""
    stripe_test_key: str = Field(default="", repr=False)
    stripe_webhook_secret: str = Field(default="", repr=False)
    stripe_starter_price: str = ""
    stripe_team_price: str = ""
    bootstrap_user: str = "admin"
    bootstrap_password: str = ""
    max_upload_bytes: int = 500 * 1024 * 1024
    max_concurrent_jobs: int = 4
    default_user_quota_bytes: int = 5 * 1024**3
    ingress_upload_multiplier: int = 3
    token_minutes: int = 60
    public_base_url: str = "http://localhost:8000"
    github_oidc_audience: str = "packsphere"
    github_oidc_rules: str = "[]"

    storage_backend: str = "local"  # local | nfs | cephfs | s3
    registry_backend: str = "posix"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""  # e.g. Ceph RGW HTTPS endpoint
    s3_region: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_encryption: str = "AES256"

    backup_path: str = ""  # defaults to <storage_root>/backup for POSIX
    backup_prefix: str = "backup"  # S3 prefix, configurable by administrator
    backup_retention_days: int = 30
    backup_interval_hours: int = 24
    backup_enabled: bool = False
    backup_peer_urls: str = "[]"  # HTTPS endpoints for optional replica copies
    backup_peer_token: str = ""  # shared secret for backup replica ingestion

    @field_validator("jwt_secret", "bootstrap_password")
    @classmethod
    def reject_example_secrets(cls, value: str) -> str:
        # Workers do not need a JWT key. An absent bootstrap password disables seeding.
        if value:
            _reject_example(value)
        return value

    @field_validator("database_url")
    @classmethod
    def reject_example_database_password(cls, value: str) -> str:
        if value.startswith(("postgresql:", "postgresql+")):
            try:
                url = make_url(value)
            except (ArgumentError, ValueError):
                # Parser exceptions can quote the offending part of a malformed URI.
                raise ValueError("Invalid PostgreSQL connection URL") from None
            # Keep socket, peer and external authentication without an embedded password.
            if url.password is not None:
                _reject_example(url.password)
            for password in url.normalized_query.get("password", ()):
                _reject_example(password)
        return value
