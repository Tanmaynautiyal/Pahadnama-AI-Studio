"""Cryptographic primitives: Argon2 password hashing and JWT encoding.

Only this module touches secrets and algorithms — services and routes never
see raw tokens or hash parameters.
"""
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.exceptions import AppError, ValidationAppError

_hasher = PasswordHasher(
    time_cost=settings.ARGON2_TIME_COST,
    memory_cost=settings.ARGON2_MEMORY_KIB,
    parallelism=settings.ARGON2_PARALLELISM,
)


class InvalidTokenError(AppError):
    """Access or refresh token that is malformed, expired or revoked."""

    status_code = 401
    code = "invalid_token"


# ---------------------------------------------------------------------------
# Password hashing (Argon2id)
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, password_hash: str) -> bool:
    """Constant-time verification; returns False for malformed hashes."""
    try:
        return _hasher.verify(password_hash, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError, ValueError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """True when Argon2 parameters changed and the hash should be upgraded."""
    return _hasher.check_needs_rehash(password_hash)


# ---------------------------------------------------------------------------
# JWT (access tokens only; refresh tokens are opaque DB rows)
# ---------------------------------------------------------------------------

def create_access_token(
    *, user_id: int, role: str, token_version: int = 0
) -> tuple[str, datetime]:
    """Return (token, expires_at). Standard claims only — no sensitive data."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "ver": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    return token, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate; raises InvalidTokenError on any failure."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"], options={"require": ["sub","iat","exp","jti","ver","role"]})
    except jwt.ExpiredSignatureError as exc:
        raise InvalidTokenError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError("Could not validate token") from exc


# ---------------------------------------------------------------------------
# Symmetric secret encryption (Fernet) for stored provider/social tokens
# ---------------------------------------------------------------------------

def _cipher() -> Fernet:
    return Fernet(settings.AI_ENCRYPTION_KEY)


def encrypt_secret(plain: str) -> str:
    """Encrypt a sensitive credential for database storage."""
    return _cipher().encrypt(plain.encode()).decode()


def decrypt_secret(token: str, *, error_message: str = "Stored credential is invalid or unreadable.") -> str:
    """Decrypt a stored credential; raises ValidationAppError if key changed or corrupt."""
    try:
        return _cipher().decrypt(token.encode()).decode()
    except InvalidToken:
        raise ValidationAppError(error_message) from None
