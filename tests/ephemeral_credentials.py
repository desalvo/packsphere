"""One private set of credentials per test interpreter, with no environment overrides."""

import secrets


def fresh_password():
    """Meet local complexity rules without relying on a particular random draw."""
    return "Aa1!" + secrets.token_hex(24)


# Pytest loads the server and its client helpers in the same interpreter.
# External clients receive the same password via their private input channel.
TEST_PASSWORD = fresh_password()
TEST_JWT_SECRET = secrets.token_urlsafe(48)
