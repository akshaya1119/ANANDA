import pytest
import jwt as pyjwt

from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


def test_hash_password_never_returns_plaintext():
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong password", hashed)


def test_create_and_decode_access_token_roundtrip():
    token = create_access_token(user_id="1", username="akmish", full_name="A K Mishra", role="admin", university_id="VKSU")
    claims = decode_access_token(token)
    assert claims["unique_name"] == "akmish"
    assert claims["role"] == "admin"
    assert claims["university_id"] == "VKSU"


def test_decode_expired_token_raises(monkeypatch):
    from app import security

    monkeypatch.setattr(security.get_settings(), "JWT_EXPIRE_HOURS", -1)
    token = create_access_token(user_id="1", username="x", full_name="X", role="operator", university_id=None)
    with pytest.raises(pyjwt.ExpiredSignatureError):
        decode_access_token(token)
