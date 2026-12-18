"""Fail-closed operational inspection of all deployed APT/RPM trusted keyrings.

Does not sign repositories, update keyrings or handle private key material.
"""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import ExitStack

from .signing_policy import SigningPolicyError, configured_signing_policy
from .repositories import PublishError, _isolated_apt_trust, _isolated_rpm_trust


def inspect_trust(*, apt: bool = True, rpm: bool = True) -> dict:
    """Check exact active signer coverage by building the same isolated stores used at publish time."""
    if not apt and not rpm:
        raise SigningPolicyError("At least one repository format must be selected")
    policy = configured_signing_policy()
    if policy is None:
        raise SigningPolicyError("Repository signer policy is not configured")
    # Neither result is returned until *both* isolated imports have succeeded.
    with ExitStack() as stack:
        if apt:
            stack.enter_context(_isolated_apt_trust(policy))
        if rpm:
            stack.enter_context(_isolated_rpm_trust(policy))
        return {
            "verified": True,
            "formats": [name for name, enabled in [("apt", apt), ("rpm", rpm)] if enabled],
            "active_fingerprints": sorted(policy.active),
            "retired_fingerprints": sorted(policy.retired),
        }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("all", "apt", "rpm"), default="all")
    args = parser.parse_args(argv)
    try:
        result = inspect_trust(apt=args.format in ("all", "apt"), rpm=args.format in ("all", "rpm"))
    except (PublishError, SigningPolicyError, OSError, ValueError) as exc:
        print(json.dumps({"verified": False, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
