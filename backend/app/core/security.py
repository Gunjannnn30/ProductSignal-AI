import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt

SESSION_COOKIE_NAME = "ps_session"
CSRF_COOKIE_NAME = "ps_csrf"
CSRF_HEADER_NAME = "x-csrf-token"


def utcnow() -> datetime:
    return datetime.now(UTC)


def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(24)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_csrf_token(cookie_token: str | None, header_token: str | None) -> bool:
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token, header_token)


def session_expiry(hours: int) -> datetime:
    return utcnow() + timedelta(hours=hours)


def sanitize_csv_cell(value: str | None) -> str:
    """Neutralize spreadsheet formula injection characters in CSV values."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text
