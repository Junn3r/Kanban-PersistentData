"""Password hashing and session token utilities.

Sessions are stateless: a signed token in an HttpOnly cookie containing the
user id, expiry timestamp, and an HMAC-SHA256 signature. The signing secret is
loaded from the PM_SECRET_KEY env var; if unset, a random secret is generated
and persisted next to the database so it survives restarts.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from fastapi import Cookie, HTTPException, Request

PBKDF2_ITERATIONS = 200_000
PBKDF2_HASH = "sha256"
SALT_BYTES = 16
SESSION_COOKIE_NAME = "pm_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 14  # 14 days


def _secret_file() -> Path:
    from app.database import get_database_path

    return get_database_path().parent / ".pm_session_secret"


def get_secret_key() -> bytes:
    env_value = os.environ.get("PM_SECRET_KEY", "").strip()
    if env_value:
        return env_value.encode("utf-8")

    secret_file = _secret_file()
    if secret_file.exists():
        try:
            data = secret_file.read_bytes().strip()
            if data:
                return data
        except OSError:
            pass

    new_secret = secrets.token_hex(32).encode("ascii")
    try:
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        secret_file.write_bytes(new_secret)
        try:
            os.chmod(secret_file, 0o600)
        except OSError:
            pass
    except OSError:
        pass
    return new_secret


def hash_password(password: str) -> str:
    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.pbkdf2_hmac(
        PBKDF2_HASH, password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return f"pbkdf2_{PBKDF2_HASH}${PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not stored or not isinstance(stored, str):
        return False
    try:
        scheme, iterations_text, salt_hex, hash_hex = stored.split("$")
    except ValueError:
        return False
    if scheme != f"pbkdf2_{PBKDF2_HASH}":
        return False
    try:
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac(PBKDF2_HASH, password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def create_session_token(user_id: int, *, now: Optional[int] = None) -> str:
    issued = int(now if now is not None else time.time())
    expires_at = issued + SESSION_TTL_SECONDS
    payload = f"{user_id}.{expires_at}"
    signature = hmac.new(get_secret_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"


def parse_session_token(token: str, *, now: Optional[int] = None) -> Optional[int]:
    if not token or "." not in token:
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    user_part, expires_part, signature = parts
    payload = f"{user_part}.{expires_part}"
    expected = hmac.new(get_secret_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return None
    try:
        user_id = int(user_part)
        expires_at = int(expires_part)
    except ValueError:
        return None
    current = int(now if now is not None else time.time())
    if expires_at < current:
        return None
    return user_id


@dataclass
class CurrentUser:
    id: int
    username: str
    display_name: str


def get_current_user_from_request(
    request: Request,
    session_cookie: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> CurrentUser:
    # Allow the cookie to be passed via header for tests/clients without cookie jars.
    token = session_cookie
    if not token:
        header = request.headers.get("authorization", "")
        if header.lower().startswith("bearer "):
            token = header[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")

    user_id = parse_session_token(token)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")

    from app.database import get_user_by_id

    record = get_user_by_id(user_id)
    if record is None:
        raise HTTPException(status_code=401, detail="User no longer exists.")
    return CurrentUser(id=record["id"], username=record["username"], display_name=record["display_name"])


def get_optional_user_from_request(
    request: Request,
    session_cookie: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> Optional[CurrentUser]:
    try:
        return get_current_user_from_request(request, session_cookie)
    except HTTPException:
        return None
