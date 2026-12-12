"""Password and token primitive tests."""

from app.core.config import Settings
from app.modules.auth.security import (
    email_bucket,
    generate_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)


def _settings() -> Settings:
    return Settings(
        environment="test",
        argon2_memory_kib=8192,
        argon2_time_cost=1,
        argon2_parallelism=1,
    )


def test_password_hash_round_trip_and_salting() -> None:
    settings = _settings()
    first = hash_password("correct horse battery staple", settings)
    second = hash_password("correct horse battery staple", settings)

    assert first != second
    assert verify_password("correct horse battery staple", first, settings)
    assert not verify_password("wrong password", first, settings)


def test_invalid_hash_does_not_raise() -> None:
    settings = _settings()

    assert verify_password("anything", "not-an-argon2-hash", settings) is False


def test_current_parameters_do_not_require_rehash() -> None:
    settings = _settings()
    password_hash = hash_password("correct horse battery staple", settings)

    assert password_needs_rehash(password_hash, settings) is False


def test_tokens_are_opaque_and_hashed_deterministically() -> None:
    token = generate_token()

    assert len(token) >= 40
    assert token != generate_token()
    assert hash_token(token) == hash_token(token)
    assert len(hash_token(token)) == 64


def test_email_bucket_is_case_and_space_insensitive() -> None:
    assert email_bucket("  User@Example.com ") == email_bucket("user@example.com")
    assert email_bucket("a@example.com") != email_bucket("b@example.com")
