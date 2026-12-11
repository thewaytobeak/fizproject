"""Password hashing (bcrypt) and JWT helpers."""
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _make_token(user_id: int, role: str, kind: str, expires: timedelta) -> str:
    s = get_settings()
    payload = {
        "sub": str(user_id),
        "role": role,
        "typ": kind,
        "jti": uuid.uuid4().hex,
        "exp": datetime.now(UTC) + expires,
    }
    return jwt.encode(payload, s.jwt_secret_key, algorithm=s.jwt_algorithm)


def create_access_token(user_id: int, role: str) -> str:
    s = get_settings()
    return _make_token(user_id, role, "access", timedelta(minutes=s.access_token_expire_minutes))


def create_refresh_token(user_id: int, role: str) -> str:
    s = get_settings()
    return _make_token(user_id, role, "refresh", timedelta(days=s.refresh_token_expire_days))


def decode_token(token: str, expected_type: str) -> dict | None:
    s = get_settings()
    try:
        payload = jwt.decode(token, s.jwt_secret_key, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != expected_type:
        return None
    return payload
