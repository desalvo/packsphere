from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher

passwords = PasswordHasher()


def encode_token(secret, user_id, minutes, *, epoch=0):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "epoch": epoch, "iat": now, "exp": now + timedelta(minutes=minutes), "iss": "packsphere"},
        secret,
        algorithm="HS256",
    )


def decode_token(secret, token):
    return jwt.decode(
        token, secret, algorithms=["HS256"], issuer="packsphere", options={"require": ["sub", "exp", "iss"]}
    )
