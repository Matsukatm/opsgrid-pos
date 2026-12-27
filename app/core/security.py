"""Password hashing, tokens and keyed digests."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.app_config import config

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(48)


def token_digest(value: str) -> str:
    return hmac.new(config().jwt_secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def constant_equal(left: str, right: str) -> bool:
    return bool(right) and hmac.compare_digest(left.encode(), right.encode())


def sign(claims: dict[str, Any], purpose: str, minutes: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {**claims, "typ": purpose, "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, config().jwt_secret, algorithm="HS256")


def unsign(token: str, purpose: str) -> dict[str, Any] | None:
    try:
        claims = jwt.decode(token, config().jwt_secret, algorithms=["HS256"],
                            options={"require": ["exp", "iat", "typ"]})
    except jwt.PyJWTError:
        return None
    return claims if claims.get("typ") == purpose else None
