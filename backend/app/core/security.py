import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return an Argon2 password hash."""
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """Verify a password against its stored hash."""
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(
    user_id: UUID,
    token_version: int,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(UTC)
    expires_at = now + (
        expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )

    payload = {
        "sub": str(user_id),
        "jti": str(uuid4()),
        "iat": now,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "type": "access",
        "tv": token_version,
    }

    if (
        not isinstance(payload.get("tv"), int)
        or isinstance(payload.get("tv"), bool)
        or payload["tv"] < 0
    ):
        raise jwt.InvalidTokenError("Invalid token version.")

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={
            "require": ["sub", "jti", "iat", "exp", "iss", "aud"],
        },
    )

    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")

    return payload


def create_csrf_token() -> str:
    """Create a signed double-submit CSRF token."""
    nonce = secrets.token_urlsafe(32)

    signature = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"{nonce}.{signature}"


def verify_csrf_token(token: str) -> bool:
    """Verify the signature of a double-submit CSRF token."""
    try:
        nonce, supplied_signature = token.rsplit(".", 1)
    except ValueError:
        return False

    if not nonce or not supplied_signature:
        return False

    expected_signature = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        supplied_signature,
        expected_signature,
    )
