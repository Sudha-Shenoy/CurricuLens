"""
CurricuLens Authentication Service
Provides local user registration, PBKDF2-HMAC-SHA256 password hashing,
input validation, and server-side session token management persisted to JSON.

Note: Designed for local academic demonstration. Uses local JSON files
(`backend/data/auth/`) and Bearer session tokens rather than an external
identity provider or HTTPS-only cookies.
"""

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, Optional

from app.config import settings
from app.services.storage_utils import (
    get_subdir,
    get_store_lock,
    atomic_write_json,
    safe_read_json,
)

AUTH_DIR = get_subdir("auth")
USERS_FILE = AUTH_DIR / "users.json"
SESSIONS_FILE = AUTH_DIR / "sessions.json"

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
SESSION_TTL_HOURS = settings.SESSION_TTL_HOURS


def reload_storage_paths() -> None:
    """Refreshes AUTH_DIR/USERS_FILE/SESSIONS_FILE from current CURRICULENS_DATA_DIR."""
    global AUTH_DIR, USERS_FILE, SESSIONS_FILE
    with get_store_lock("auth"):
        AUTH_DIR = get_subdir("auth")
        USERS_FILE = AUTH_DIR / "users.json"
        SESSIONS_FILE = AUTH_DIR / "sessions.json"


class AuthError(Exception):
    """Domain exception for authentication and validation failures."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def _load_json_dict(path: Path) -> Dict[str, Any]:
    data = safe_read_json(path, store_label="AuthStore")
    return data if isinstance(data, dict) else {}


def _save_json_dict(path: Path, data: Dict[str, Any]) -> None:
    atomic_write_json(path, data)


def _hash_password(password: str, salt_hex: Optional[str] = None) -> tuple[str, str]:
    """Hashes password with PBKDF2-HMAC-SHA256 (200,000 iterations) and a random 16-byte salt."""
    if not salt_hex:
        salt_bytes = secrets.token_bytes(16)
        salt_hex = salt_bytes.hex()
    else:
        salt_bytes = bytes.fromhex(salt_hex)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 200_000)
    return salt_hex, dk.hex()


def _verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    _, computed_hash = _hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(computed_hash, expected_hash_hex)


def _sanitize_user(user_rec: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "user_id": user_rec["user_id"],
        "name": user_rec["name"],
        "email": user_rec["email"],
        "created_at": user_rec["created_at"],
    }


def _issue_session_token(user_id: str) -> str:
    with get_store_lock("auth"):
        sessions = _load_json_dict(SESSIONS_FILE)
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=SESSION_TTL_HOURS)
        sessions[token] = {
            "user_id": user_id,
            "created_at": now.isoformat(),
            "expires_at": expires.isoformat(),
        }
        _save_json_dict(SESSIONS_FILE, sessions)
        return token


def register_user(name: str, email: str, password: str, confirm_password: str) -> Dict[str, Any]:
    """Validates registration input, hashes password, persists user, and creates a session."""
    clean_name = (name or "").strip()
    clean_email = (email or "").strip().lower()

    if len(clean_name) < 2:
        raise AuthError("Full name must be at least 2 characters long.", status_code=400)
    if len(clean_name) > 80:
        raise AuthError("Full name must be 80 characters or fewer.", status_code=400)

    if not clean_email or not EMAIL_REGEX.match(clean_email):
        raise AuthError("Please enter a valid email address.", status_code=400)

    if not password or len(password) < 8:
        raise AuthError("Password must be at least 8 characters long.", status_code=400)
    if len(password) > 128:
        raise AuthError("Password must be 128 characters or fewer.", status_code=400)
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AuthError("Password must include at least one letter and one number.", status_code=400)
    if password != confirm_password:
        raise AuthError("Password and confirm password do not match.", status_code=400)

    with get_store_lock("auth"):
        users = _load_json_dict(USERS_FILE)
        if clean_email in users:
            raise AuthError("An account with this email address already exists.", status_code=409)

        salt_hex, pw_hash_hex = _hash_password(password)
        user_id = f"usr_{uuid.uuid4().hex[:10]}"
        user_record = {
            "user_id": user_id,
            "name": clean_name,
            "email": clean_email,
            "password_salt": salt_hex,
            "password_hash": pw_hash_hex,
            "hash_algorithm": "pbkdf2_hmac_sha256_200000",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        users[clean_email] = user_record
        _save_json_dict(USERS_FILE, users)
        token = _issue_session_token(user_id)

    return {
        "success": True,
        "message": "Account registered successfully.",
        "token": token,
        "user": _sanitize_user(user_record),
    }


def login_user(email: str, password: str) -> Dict[str, Any]:
    """Authenticates user credentials against stored PBKDF2 hashes and issues a session token."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not EMAIL_REGEX.match(clean_email):
        raise AuthError("Please enter a valid email address.", status_code=400)
    if not password or len(password) > 128:
        raise AuthError("Password is required.", status_code=400)

    with get_store_lock("auth"):
        users = _load_json_dict(USERS_FILE)
        user_record = users.get(clean_email)
        if not user_record:
            raise AuthError("Invalid email address or password.", status_code=401)

        if not _verify_password(
            password,
            salt_hex=user_record.get("password_salt", ""),
            expected_hash_hex=user_record.get("password_hash", ""),
        ):
            raise AuthError("Invalid email address or password.", status_code=401)

        token = _issue_session_token(user_record["user_id"])

    return {
        "success": True,
        "message": "Signed in successfully.",
        "token": token,
        "user": _sanitize_user(user_record),
    }


def get_user_from_token(token: Optional[str]) -> Dict[str, Any]:
    """Validates a Bearer session token and returns the associated sanitized user."""
    if not token or len(token) > 512:
        raise AuthError("Authentication required.", status_code=401)

    with get_store_lock("auth"):
        sessions = _load_json_dict(SESSIONS_FILE)
        sess = sessions.get(token)
        if not sess:
            raise AuthError("Invalid or expired session token.", status_code=401)

        expires_str = sess.get("expires_at")
        if expires_str:
            try:
                expires_at = datetime.fromisoformat(expires_str)
                if datetime.now(timezone.utc) > expires_at:
                    sessions.pop(token, None)
                    _save_json_dict(SESSIONS_FILE, sessions)
                    raise AuthError("Session has expired. Please sign in again.", status_code=401)
            except ValueError:
                sessions.pop(token, None)
                _save_json_dict(SESSIONS_FILE, sessions)
                raise AuthError("Invalid session expiration metadata.", status_code=401)

        users = _load_json_dict(USERS_FILE)
        user_id = sess.get("user_id")
        for rec in users.values():
            if rec.get("user_id") == user_id:
                return _sanitize_user(rec)

    raise AuthError("User account no longer exists.", status_code=401)


def logout_token(token: Optional[str]) -> bool:
    """Invalidates the active session token."""
    if not token:
        return False
    with get_store_lock("auth"):
        sessions = _load_json_dict(SESSIONS_FILE)
        if token in sessions:
            sessions.pop(token, None)
            _save_json_dict(SESSIONS_FILE, sessions)
            return True
        return False
