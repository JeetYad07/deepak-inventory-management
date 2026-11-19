from datetime import timedelta
import jwt
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)


def test_password_hashing():
    password = "MySecurePassword123!"
    hashed = get_password_hash(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_generation_and_decoding():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    role = "OWNER"

    token = create_access_token(subject=user_id, role=role)
    assert isinstance(token, str)

    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == user_id
    assert payload["role"] == role
    assert "exp" in payload


def test_jwt_token_expiration():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    role = "SUPERVISOR"

    # Token expired 10 minutes ago
    expired_token = create_access_token(
        subject=user_id,
        role=role,
        expires_delta=timedelta(minutes=-10)
    )

    payload = decode_access_token(expired_token)
    assert payload is None


def test_jwt_invalid_token():
    payload = decode_access_token("completely.invalid.token")
    assert payload is None
