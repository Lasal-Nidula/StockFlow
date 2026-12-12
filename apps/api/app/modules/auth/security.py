"""Password hashing and opaque token primitives."""

import hashlib
import secrets
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings


@lru_cache(maxsize=8)
def _hasher(memory_kib: int, time_cost: int, parallelism: int) -> PasswordHasher:
    return PasswordHasher(
        memory_cost=memory_kib,
        time_cost=time_cost,
        parallelism=parallelism,
        hash_len=32,
        salt_len=16,
    )


def _get_hasher(settings: Settings) -> PasswordHasher:
    return _hasher(
        settings.argon2_memory_kib,
        settings.argon2_time_cost,
        settings.argon2_parallelism,
    )


def hash_password(password: str, settings: Settings) -> str:
    """Hash a password with Argon2id and a per-password random salt."""
    return _get_hasher(settings).hash(password)


def verify_password(password: str, password_hash: str, settings: Settings) -> bool:
    """Return whether the password matches the stored Argon2id hash."""
    try:
        return _get_hasher(settings).verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str, settings: Settings) -> bool:
    """Return whether a stored hash predates the current Argon2 parameters."""
    try:
        return _get_hasher(settings).check_needs_rehash(password_hash)
    except (VerificationError, InvalidHashError):
        return True


@lru_cache(maxsize=8)
def _dummy_hash(memory_kib: int, time_cost: int, parallelism: int) -> str:
    return _hasher(memory_kib, time_cost, parallelism).hash(
        "stockflow-dummy-password-for-timing-equalization"
    )


def consume_dummy_verification(settings: Settings) -> None:
    """Perform a hash verification to reduce account-enumeration timing signals."""
    verify_password(
        "not-the-real-password",
        _dummy_hash(
            settings.argon2_memory_kib,
            settings.argon2_time_cost,
            settings.argon2_parallelism,
        ),
        settings,
    )


def generate_token() -> str:
    """Generate a 256-bit opaque token for sessions or account links."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Hash a token before persistence or lookup."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def email_bucket(email: str) -> str:
    """Derive a non-reversible rate-limit bucket for an email address."""
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()
