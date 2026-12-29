import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User

JWT_SECRET = os.getenv("JWT_SECRET", "404E635266556A586E3272357538782F413F4428472B4B6250645367566B5970")
OTP_PEPPER = os.getenv("OTP_PEPPER") or JWT_SECRET
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7

SESSION_COOKIE_NAME = "derma_session"
OAUTH_STATE_COOKIE_NAME = "derma_oauth_state"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _cookie_secure() -> bool:
    return os.getenv("COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes", "on"}


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


get_password_hash = hash_password


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        normalized_hash = hashed_password
        if normalized_hash.startswith("$2a$"):
            normalized_hash = "$2b$" + normalized_hash[4:]

        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            normalized_hash.encode("utf-8")
        )
    except Exception:
        return False


def create_access_token(subject: str) -> str:
    expires_delta = timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": subject,
        "exp": expire,
        "iat": datetime.now(timezone.utc)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return payload.get("sub")
    except Exception:
        return None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(),
        max_age=ACCESS_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def generate_otp_code(length: int = 6) -> str:
    upper = 10 ** length
    return f"{secrets.randbelow(upper):0{length}d}"


def hash_otp(email: str, purpose: str, otp_code: str) -> str:
    salt = secrets.token_hex(16)
    msg = f"{email.lower().strip()}:{purpose}:{otp_code.strip()}".encode("utf-8")
    key = f"{OTP_PEPPER}:{salt}".encode("utf-8")
    digest = hmac.new(key, msg, hashlib.sha256).hexdigest()
    return f"{salt}${digest}"


def verify_otp_hash(email: str, purpose: str, otp_code: str, stored_hash: str) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    msg = f"{email.lower().strip()}:{purpose}:{otp_code.strip()}".encode("utf-8")
    key = f"{OTP_PEPPER}:{salt}".encode("utf-8")
    computed = hmac.new(key, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, expected_digest)


def generate_verification_token() -> str:
    return secrets.token_urlsafe(32)


def hash_verification_token(token: str) -> str:
    return hmac.new(OTP_PEPPER.encode("utf-8"), token.encode("utf-8"), hashlib.sha256).hexdigest()


def create_oauth_state() -> str:
    nonce = secrets.token_urlsafe(24)
    ts = str(int(time.time()))
    payload = f"{nonce}.{ts}"
    sig = hmac.new(JWT_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_oauth_state(state_param: Optional[str], state_cookie: Optional[str], max_age_seconds: int = 600) -> bool:
    if not state_param or not state_cookie:
        return False
    if not hmac.compare_digest(state_param, state_cookie):
        return False
    parts = state_param.split(".")
    if len(parts) != 3:
        return False
    nonce, ts_str, sig = parts
    payload = f"{nonce}.{ts_str}"
    expected_sig = hmac.new(JWT_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return False
    try:
        issued_at = int(ts_str)
    except ValueError:
        return False
    now = int(time.time())
    return 0 <= (now - issued_at) <= max_age_seconds


def verify_google_id_token(id_token_str: str, expected_client_id: Optional[str] = None) -> Dict[str, Any]:
    """Cryptographically validate a Google ID token against Google's public keys."""
    client_id = (expected_client_id or os.getenv("GOOGLE_CLIENT_ID") or "").strip()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server."
        )
    if not id_token_str or not id_token_str.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Google ID token."
        )
    try:
        id_info = google_id_token.verify_oauth2_token(
            id_token_str.strip(),
            google_requests.Request(),
            client_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google ID token."
        ) from exc

    if id_info.get("iss") not in {"accounts.google.com", "https://accounts.google.com"}:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google token issuer."
        )

    if not id_info.get("email_verified") or not id_info.get("email"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google account email is not verified."
        )

    return id_info


def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    resolved_token = token or request.cookies.get(SESSION_COOKIE_NAME)
    if not resolved_token:
        raise credentials_exception

    email = decode_access_token(resolved_token)
    if not email:
        raise credentials_exception

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated"
        )
    return user
