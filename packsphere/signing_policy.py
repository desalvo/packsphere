"""Explicit administrator-managed trust policy for repository signer fingerprints.

This file never contains private keys. Callers supply fingerprints from their
trusted deployment configuration, not from downloaded repository metadata.
"""

from __future__ import annotations
from dataclasses import dataclass
import re

_FINGERPRINT = re.compile(r"^[0-9A-Fa-f]{40}(?:[0-9A-Fa-f]{24})?$")


class SigningPolicyError(ValueError):
    pass


def normalize_fingerprint(value: str) -> str:
    if not isinstance(value, str) or not _FINGERPRINT.fullmatch(value):
        raise SigningPolicyError("Expected 40- or 64-character hexadecimal fingerprint")
    return value.upper()


@dataclass(frozen=True)
class SigningPolicy:
    """Trusted active/retired signers; fail closed on an unknown signer.

    Rotation is performed by deploying an updated policy, initially with old
    and new signers active, then retiring old fingerprints after clients update.
    """

    active: frozenset[str]
    retired: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        active = frozenset(normalize_fingerprint(f) for f in self.active)
        retired = frozenset(normalize_fingerprint(f) for f in self.retired)
        if not active or active & retired:
            raise SigningPolicyError("Require active signing keys disjoint from retired keys")
        object.__setattr__(self, "active", active)
        object.__setattr__(self, "retired", retired)

    def verify(self, signer: str) -> str:
        value = normalize_fingerprint(signer)
        if value in self.retired or value not in self.active:
            raise SigningPolicyError("Signer is not an active trusted repository key")
        return value


def signed_repositories_required() -> bool:
    """Strict deployment gate; reject typo-prone security boolean values."""
    import os

    value = os.environ.get("PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES", "false").strip().lower()
    if value not in {"true", "false", "1", "0"}:
        raise SigningPolicyError("Invalid PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES value")
    return value in {"true", "1"}


def configured_signing_policy() -> SigningPolicy | None:
    """Read an administrator-controlled signer allowlist on every publication.

    No signer identity or private key is accepted from repository content.
    An explicitly configured policy fails closed on missing/malformed values.
    """
    import os

    active = os.environ.get("PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE")
    retired = os.environ.get("PACKSPHERE_REPOSITORY_SIGNERS_RETIRED", "")
    if active is None:
        if signed_repositories_required():
            raise SigningPolicyError("Signed-only mode requires an active signer allowlist")
        if retired.strip():
            raise SigningPolicyError("Retired repository keys require an active signing policy")
        return None
    if not active.strip():
        raise SigningPolicyError("Configured repository signing policy cannot be empty")
    entries = [item.strip() for item in active.split(",")]
    old = [item.strip() for item in retired.split(",") if item.strip()]
    if any(not item for item in entries) or len({item.upper() for item in entries}) != len(entries):
        raise SigningPolicyError("Malformed or duplicate active signers")
    if len({item.upper() for item in old}) != len(old):
        raise SigningPolicyError("Duplicate retired signers")
    return SigningPolicy(frozenset(entries), frozenset(old))
