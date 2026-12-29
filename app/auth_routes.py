import hmac
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode, urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.auth import (
    OAUTH_STATE_COOKIE_NAME,
    clear_session_cookie,
    create_access_token,
    create_oauth_state,
    generate_otp_code,
    generate_verification_token,
    get_current_user,
    hash_otp,
    hash_verification_token,
    set_session_cookie,
    verify_google_id_token,
    verify_oauth_state,
    verify_otp_hash,
    verify_password,
)
from app.db import get_db
from app.email_service import (
    EmailDeliveryError,
    EmailServiceNotConfiguredError,
    RecipientNotFoundError,
    SMTPEmailService,
    get_email_service,
    is_smtp_configured,
)
from app.longitudinal import resolve_safe_upload_path
from app.models import EmailOTP, SkinAnalysis, User
from app.schemas import (
    AuthConfigResponse,
    AuthResponse,
    DeleteAccountRequest,
    DeleteAccountResponse,
    GoogleAuthRequest,
    OtpRegisterRequest,
    SendOtpRequest,
    SendOtpResponse,
    UserResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.validators import (
    SUPPORTED_COUNTRIES,
    validate_email_address,
    validate_mobile_for_country,
)

logger = logging.getLogger("derma.auth")
router = APIRouter(prefix="/api/auth", tags=["Auth"])

_GOOGLE_PLACEHOLDERS = {
    "",
    "your-google-client-id.apps.googleusercontent.com",
    "your-google-client-secret",
}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _google_credentials() -> tuple[str, str]:
    client_id = (os.getenv("GOOGLE_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("GOOGLE_CLIENT_SECRET") or "").strip()
    if client_id.lower() in _GOOGLE_PLACEHOLDERS or client_secret.lower() in _GOOGLE_PLACEHOLDERS:
        return "", ""
    return client_id, client_secret


def _error_json(status_code: int, detail: str, error_code: str, **extra) -> JSONResponse:
    content = {"detail": detail, "error_code": error_code}
    content.update(extra)
    return JSONResponse(status_code=status_code, content=content)


def _build_auth_payload(user: User, token: str) -> dict:
    return {
        "token": token,
        "access_token": token,
        "token_type": "Bearer",
        "user": UserResponse.model_validate(user),
    }


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def _find_or_create_google_user(db: Session, id_info: dict) -> User:
    sub = str(id_info.get("sub") or "").strip()
    email = str(id_info.get("email") or "").lower().strip()
    given_name = (id_info.get("given_name") or "").strip()[:60]
    family_name = (id_info.get("family_name") or "").strip()[:60]
    full_name = (id_info.get("name") or f"{given_name} {family_name}".strip() or email.split("@")[0]).strip()[:100]
    picture = (id_info.get("picture") or "").strip()[:500] or None

    user = None
    if sub:
        user = db.query(User).filter(User.google_sub == sub).first()
    if not user:
        user = db.query(User).filter(User.email == email).first()

    now = datetime.now(timezone.utc)
    if user:
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account has been deactivated",
            )
        if sub and not user.google_sub:
            user.google_sub = sub
        user.email_verified = True
        if not user.first_name and given_name:
            user.first_name = given_name
        if not user.last_name and family_name:
            user.last_name = family_name
        if picture and not user.avatar_url:
            user.avatar_url = picture
        if user.auth_provider == "local":
            user.auth_provider = "local,google"
        elif "google" not in (user.auth_provider or ""):
            user.auth_provider = f"{user.auth_provider},google" if user.auth_provider else "google"
        db.commit()
        db.refresh(user)
        return user

    new_user = User(
        email=email,
        password_hash="!GOOGLE_OAUTH!",
        full_name=full_name,
        first_name=given_name or None,
        last_name=family_name or None,
        email_verified=True,
        email_updates_opt_in=False,
        terms_accepted=True,
        terms_accepted_at=now,
        auth_provider="google",
        google_sub=sub or None,
        avatar_url=picture,
        role="ROLE_USER",
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.get("/config", response_model=AuthConfigResponse)
def get_auth_config():
    """Return public authentication configuration (never exposes secrets)."""
    client_id, client_secret = _google_credentials()
    return {
        "google_enabled": bool(client_id and client_secret),
        "google_client_id": client_id or None,
        "email_otp_enabled": is_smtp_configured(),
        "otp_expire_seconds": _env_int("OTP_EXPIRE_SECONDS", 300),
        "resend_cooldown_seconds": _env_int("OTP_RESEND_COOLDOWN_SECONDS", 60),
        "countries": SUPPORTED_COUNTRIES,
    }


@router.post("/otp/send", response_model=SendOtpResponse)
def send_email_otp(
    payload: SendOtpRequest,
    request: Request,
    db: Session = Depends(get_db),
    email_service: SMTPEmailService = Depends(get_email_service),
):
    """Validate email, enforce cooldown/rate limits, and send a real OTP via SMTP."""
    try:
        clean_email = validate_email_address(payload.email)
    except ValueError as exc:
        return _error_json(status.HTTP_400_BAD_REQUEST, str(exc), "INVALID_EMAIL")

    existing_user = db.query(User).filter(User.email == clean_email).first()
    if payload.purpose == "register" and existing_user:
        return _error_json(
            status.HTTP_409_CONFLICT,
            "This email is already registered. Please sign in instead.",
            "EMAIL_ALREADY_REGISTERED",
        )

    if payload.purpose == "email_auth" and existing_user and not existing_user.is_active:
        return _error_json(
            status.HTTP_403_FORBIDDEN,
            "Your account has been deactivated.",
            "ACCOUNT_DEACTIVATED",
        )

    now = datetime.now(timezone.utc)
    expire_seconds = _env_int("OTP_EXPIRE_SECONDS", 300)
    cooldown_seconds = _env_int("OTP_RESEND_COOLDOWN_SECONDS", 60)
    max_attempts = _env_int("OTP_MAX_ATTEMPTS", 5)
    max_sends = _env_int("OTP_RATE_LIMIT_MAX_SENDS", 5)
    window_seconds = _env_int("OTP_RATE_LIMIT_WINDOW_SECONDS", 900)
    client_ip = _client_ip(request)

    # Resend cooldown check
    latest_otp = (
        db.query(EmailOTP)
        .filter(EmailOTP.email == clean_email, EmailOTP.purpose == payload.purpose)
        .order_by(EmailOTP.id.desc())
        .first()
    )
    if latest_otp and now < _as_utc(latest_otp.resend_available_at):
        retry_after = max(1, int((_as_utc(latest_otp.resend_available_at) - now).total_seconds()))
        return _error_json(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Please wait {retry_after} seconds before requesting another verification code.",
            "OTP_COOLDOWN",
            retry_after_seconds=retry_after,
        )

    # Sliding window rate limit per email
    window_start = now - timedelta(seconds=window_seconds)
    recent_email_sends = (
        db.query(EmailOTP)
        .filter(EmailOTP.email == clean_email, EmailOTP.created_at >= window_start)
        .count()
    )
    if recent_email_sends >= max_sends:
        return _error_json(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many verification code requests for this email. Please try again later.",
            "OTP_RATE_LIMITED",
        )

    if client_ip not in {"unknown", "testclient", "127.0.0.1"}:
        recent_ip_sends = (
            db.query(EmailOTP)
            .filter(EmailOTP.ip_address == client_ip, EmailOTP.created_at >= window_start)
            .count()
        )
        if recent_ip_sends >= max(25, max_sends * 5):
            return _error_json(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Too many verification requests from your network. Please try again later.",
                "OTP_IP_RATE_LIMITED",
            )

    otp_code = generate_otp_code(6)
    otp_digest = hash_otp(clean_email, payload.purpose, otp_code)

    try:
        email_service.send_otp_email(
            to_email=clean_email,
            otp_code=otp_code,
            purpose=payload.purpose,
            expire_minutes=max(1, expire_seconds // 60),
            recipient_name=payload.first_name or (existing_user.first_name if existing_user else None),
        )
    except RecipientNotFoundError:
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "Email doesn't exist",
            "EMAIL_DOES_NOT_EXIST",
        )
    except EmailServiceNotConfiguredError as exc:
        return _error_json(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc), "EMAIL_NOT_CONFIGURED")
    except EmailDeliveryError as exc:
        return _error_json(status.HTTP_502_BAD_GATEWAY, str(exc), "EMAIL_DELIVERY_FAILED")

    # Invalidate any prior active OTPs for this email & purpose before saving the new one
    db.query(EmailOTP).filter(
        EmailOTP.email == clean_email,
        EmailOTP.purpose == payload.purpose,
        EmailOTP.is_used == False,  # noqa: E712
    ).update({"is_used": True})

    otp_record = EmailOTP(
        email=clean_email,
        purpose=payload.purpose,
        otp_hash=otp_digest,
        expires_at=now + timedelta(seconds=expire_seconds),
        resend_available_at=now + timedelta(seconds=cooldown_seconds),
        attempts=0,
        max_attempts=max_attempts,
        is_used=False,
        ip_address=client_ip,
    )
    db.add(otp_record)
    db.commit()

    return SendOtpResponse(
        success=True,
        message="Verification code sent to your email address.",
        email=clean_email,
        expires_in_seconds=expire_seconds,
        resend_cooldown_seconds=cooldown_seconds,
        account_exists=bool(existing_user),
    )


@router.post("/otp/verify", response_model=VerifyOtpResponse)
def verify_email_otp(
    payload: VerifyOtpRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Verify an email OTP on the backend; signs in existing email_auth users or returns a verification token."""
    try:
        clean_email = validate_email_address(payload.email)
    except ValueError as exc:
        return _error_json(status.HTTP_400_BAD_REQUEST, str(exc), "INVALID_EMAIL")

    otp_clean = (payload.otp or "").strip()
    if not otp_clean.isdigit() or len(otp_clean) != 6:
        return _error_json(status.HTTP_400_BAD_REQUEST, "Please enter a valid 6-digit OTP.", "OTP_INVALID_FORMAT")

    otp_record = (
        db.query(EmailOTP)
        .filter(
            EmailOTP.email == clean_email,
            EmailOTP.purpose == payload.purpose,
            EmailOTP.is_used == False,  # noqa: E712
        )
        .order_by(EmailOTP.id.desc())
        .first()
    )
    if not otp_record:
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "No active verification code found. Please request a new OTP.",
            "OTP_NOT_FOUND",
        )

    now = datetime.now(timezone.utc)
    if now > _as_utc(otp_record.expires_at):
        otp_record.is_used = True
        db.commit()
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "Verification code has expired. Please request a new OTP.",
            "OTP_EXPIRED",
        )

    if otp_record.attempts >= otp_record.max_attempts:
        otp_record.is_used = True
        db.commit()
        return _error_json(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many incorrect attempts. Please request a new OTP.",
            "OTP_MAX_ATTEMPTS",
        )

    if not verify_otp_hash(clean_email, payload.purpose, otp_clean, otp_record.otp_hash):
        otp_record.attempts += 1
        remaining = max(0, otp_record.max_attempts - otp_record.attempts)
        if remaining == 0:
            otp_record.is_used = True
        db.commit()
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            f"Incorrect verification code. {remaining} attempt(s) remaining.",
            "OTP_INVALID",
            attempts_remaining=remaining,
        )

    existing_user = db.query(User).filter(User.email == clean_email).first()

    if payload.purpose == "email_auth" and existing_user:
        if not existing_user.is_active:
            return _error_json(
                status.HTTP_403_FORBIDDEN,
                "Your account has been deactivated.",
                "ACCOUNT_DEACTIVATED",
            )
        otp_record.is_used = True
        otp_record.verified_at = now
        existing_user.email_verified = True
        db.commit()
        db.refresh(existing_user)

        token = create_access_token(existing_user.email)
        set_session_cookie(response, token)
        return VerifyOtpResponse(
            success=True,
            message="Email verified. Signed in successfully.",
            verified=True,
            account_exists=True,
            email=clean_email,
            auth=AuthResponse(**_build_auth_payload(existing_user, token)),
        )

    # Verified for new account registration (or email_auth onboarding for a new user)
    verification_token = generate_verification_token()
    otp_record.verified_at = now
    otp_record.verification_token_hash = hash_verification_token(verification_token)
    db.commit()

    return VerifyOtpResponse(
        success=True,
        message="Email verified successfully.",
        verified=True,
        account_exists=bool(existing_user),
        email=clean_email,
        verification_token=verification_token,
    )


@router.post("/register/otp", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_with_verified_email(
    payload: OtpRegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Create a new account only after verifying email ownership via OTP."""
    if not payload.terms_accepted:
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "You must accept the Terms & Conditions to create an account.",
            "TERMS_REQUIRED",
        )

    first_name = (payload.first_name or "").strip()
    last_name = (payload.last_name or "").strip()
    if len(first_name) < 1 or len(last_name) < 1:
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "First Name and Last Name are required.",
            "NAME_REQUIRED",
        )

    try:
        clean_email = validate_email_address(payload.email)
    except ValueError as exc:
        return _error_json(status.HTTP_400_BAD_REQUEST, str(exc), "INVALID_EMAIL")

    try:
        dial_code, e164_mobile = validate_mobile_for_country(payload.country_iso, payload.mobile_number)
    except ValueError as exc:
        return _error_json(status.HTTP_400_BAD_REQUEST, str(exc), "INVALID_MOBILE")

    existing_user = db.query(User).filter(User.email == clean_email).first()
    if existing_user:
        return _error_json(
            status.HTTP_409_CONFLICT,
            "Email is already registered. Please sign in.",
            "EMAIL_ALREADY_REGISTERED",
        )

    otp_record = (
        db.query(EmailOTP)
        .filter(
            EmailOTP.email == clean_email,
            EmailOTP.purpose.in_(["register", "email_auth"]),
            EmailOTP.is_used == False,  # noqa: E712
        )
        .order_by(EmailOTP.id.desc())
        .first()
    )
    if not otp_record:
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "Please request and verify an email OTP before creating your account.",
            "EMAIL_NOT_VERIFIED",
        )

    now = datetime.now(timezone.utc)
    if payload.verification_token:
        # Allow a 15-minute window after OTP verification to finish submitting registration fields
        verified_at = _as_utc(otp_record.verified_at) if otp_record.verified_at else None
        if not verified_at or not otp_record.verification_token_hash:
            return _error_json(status.HTTP_400_BAD_REQUEST, "Email verification is incomplete.", "EMAIL_NOT_VERIFIED")
        if now > verified_at + timedelta(minutes=15):
            otp_record.is_used = True
            db.commit()
            return _error_json(
                status.HTTP_400_BAD_REQUEST,
                "Email verification session expired. Please request a new OTP.",
                "OTP_EXPIRED",
            )
        expected_hash = hash_verification_token(payload.verification_token)
        if not hmac.compare_digest(expected_hash, otp_record.verification_token_hash):
            return _error_json(status.HTTP_400_BAD_REQUEST, "Invalid verification token.", "INVALID_VERIFICATION_TOKEN")
    elif payload.otp:
        otp_clean = payload.otp.strip()
        if not otp_clean.isdigit() or len(otp_clean) != 6:
            return _error_json(status.HTTP_400_BAD_REQUEST, "Please enter a valid 6-digit OTP.", "OTP_INVALID_FORMAT")
        if now > _as_utc(otp_record.expires_at):
            otp_record.is_used = True
            db.commit()
            return _error_json(
                status.HTTP_400_BAD_REQUEST,
                "Verification code has expired. Please request a new OTP.",
                "OTP_EXPIRED",
            )
        if otp_record.attempts >= otp_record.max_attempts:
            otp_record.is_used = True
            db.commit()
            return _error_json(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Too many incorrect attempts. Please request a new OTP.",
                "OTP_MAX_ATTEMPTS",
            )
        if not verify_otp_hash(clean_email, otp_record.purpose, otp_clean, otp_record.otp_hash):
            otp_record.attempts += 1
            remaining = max(0, otp_record.max_attempts - otp_record.attempts)
            if remaining == 0:
                otp_record.is_used = True
            db.commit()
            return _error_json(
                status.HTTP_400_BAD_REQUEST,
                f"Incorrect verification code. {remaining} attempt(s) remaining.",
                "OTP_INVALID",
                attempts_remaining=remaining,
            )
    else:
        return _error_json(
            status.HTTP_400_BAD_REQUEST,
            "Please enter the 6-digit OTP sent to your email.",
            "OTP_REQUIRED",
        )

    otp_record.is_used = True
    otp_record.verified_at = otp_record.verified_at or now

    full_name = f"{first_name} {last_name}".strip()[:100]
    new_user = User(
        email=clean_email,
        password_hash="!OTP_AUTH!",
        full_name=full_name,
        first_name=first_name[:60],
        last_name=last_name[:60],
        country_code=dial_code,
        mobile_number=e164_mobile,
        email_verified=True,
        email_updates_opt_in=bool(payload.email_updates_opt_in),
        terms_accepted=True,
        terms_accepted_at=now,
        auth_provider="email_otp",
        role="ROLE_USER",
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(new_user.email)
    set_session_cookie(response, token)
    return _build_auth_payload(new_user, token)


@router.get("/google/login")
def google_oauth_login(request: Request):
    """Redirect browser to Google's official OAuth 2.0 account selection & consent screen."""
    client_id, client_secret = _google_credentials()
    if not client_id or not client_secret:
        if "application/json" in (request.headers.get("accept") or ""):
            return _error_json(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "Google OAuth 2.0 is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env.",
                "GOOGLE_NOT_CONFIGURED",
            )
        err_qs = urlencode({"oauth_error": "Google OAuth 2.0 is not configured on the server."})
        return RedirectResponse(url=f"/login.html?{err_qs}", status_code=status.HTTP_302_FOUND)

    redirect_uri = (os.getenv("GOOGLE_REDIRECT_URI") or "").strip() or str(
        request.url_for("google_oauth_callback")
    )
    # Keep loopback host consistent (localhost vs 127.0.0.1) so the OAuth state
    # cookie and session cookie share the same origin as the callback URI.
    loopback_hosts = {"localhost", "127.0.0.1", "::1"}
    parsed_cb = urlparse(redirect_uri)
    req_host = (request.url.hostname or "").lower()
    cb_host = (parsed_cb.hostname or "").lower()
    req_port = request.url.port or (443 if request.url.scheme == "https" else 80)
    cb_port = parsed_cb.port or (443 if parsed_cb.scheme == "https" else 80)
    if (
        req_host in loopback_hosts
        and cb_host in loopback_hosts
        and req_host != cb_host
        and req_port == cb_port
        and parsed_cb.scheme in {"http", "https"}
    ):
        return RedirectResponse(
            url=f"{parsed_cb.scheme}://{parsed_cb.netloc}/api/auth/google/login",
            status_code=status.HTTP_302_FOUND,
        )

    state = create_oauth_state()
    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "prompt": "select_account",
            "access_type": "online",
            "state": state,
        }
    )
    google_auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?{params}"
    redirect_resp = RedirectResponse(url=google_auth_url, status_code=status.HTTP_302_FOUND)
    redirect_resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=state,
        httponly=True,
        samesite="lax",
        max_age=600,
        path="/",
    )
    return redirect_resp


@router.get("/google/callback", name="google_oauth_callback")
def google_oauth_callback(
    request: Request,
    code: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    error: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Exchange Google authorization code, verify ID token on backend, and establish user session."""
    if error:
        err_qs = urlencode({"oauth_error": f"Google sign-in was cancelled or denied ({error})."})
        resp = RedirectResponse(url=f"/login.html?{err_qs}", status_code=status.HTTP_302_FOUND)
        resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/")
        return resp

    cookie_state = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    if not verify_oauth_state(state, cookie_state):
        err_qs = urlencode({"oauth_error": "Invalid or expired OAuth security state. Please try again."})
        resp = RedirectResponse(url=f"/login.html?{err_qs}", status_code=status.HTTP_302_FOUND)
        resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/")
        return resp

    client_id, client_secret = _google_credentials()
    if not client_id or not client_secret or not code:
        err_qs = urlencode({"oauth_error": "Google OAuth callback could not be completed."})
        resp = RedirectResponse(url=f"/login.html?{err_qs}", status_code=status.HTTP_302_FOUND)
        resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/")
        return resp

    redirect_uri = (os.getenv("GOOGLE_REDIRECT_URI") or "").strip() or str(
        request.url_for("google_oauth_callback")
    )

    try:
        with httpx.Client(timeout=12.0) as client:
            token_resp = client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
        if token_resp.status_code != 200:
            raise ValueError("Google token exchange failed")
        token_json = token_resp.json()
        raw_id_token = token_json.get("id_token")
        if not raw_id_token:
            raise ValueError("Google response did not include an ID token")
        id_info = verify_google_id_token(raw_id_token, expected_client_id=client_id)
        user = _find_or_create_google_user(db, id_info)
    except HTTPException as exc:
        err_qs = urlencode({"oauth_error": str(exc.detail)})
        resp = RedirectResponse(url=f"/login.html?{err_qs}", status_code=status.HTTP_302_FOUND)
        resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/")
        return resp
    except Exception:
        logger.error("Google OAuth callback failed during token exchange or verification.")
        err_qs = urlencode({"oauth_error": "Google authentication failed. Please try again."})
        resp = RedirectResponse(url=f"/login.html?{err_qs}", status_code=status.HTTP_302_FOUND)
        resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/")
        return resp

    token = create_access_token(user.email)
    resp = RedirectResponse(url="/login.html?google_success=1", status_code=status.HTTP_302_FOUND)
    resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/")
    set_session_cookie(resp, token)
    return resp


@router.post("/google", response_model=AuthResponse)
def google_id_token_login(
    payload: GoogleAuthRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Verify a Google ID token directly on the backend and issue an application session."""
    id_info = verify_google_id_token(payload.id_token)
    user = _find_or_create_google_user(db, id_info)
    token = create_access_token(user.email)
    set_session_cookie(response, token)
    return _build_auth_payload(user, token)


@router.get("/session", response_model=AuthResponse)
def get_authenticated_session(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
):
    """Exchange an active HttpOnly session cookie or Bearer token for current user session payload."""
    token = create_access_token(current_user.email)
    set_session_cookie(response, token)
    return _build_auth_payload(current_user, token)


@router.post("/logout")
def logout_user(response: Response):
    """Clear the HttpOnly authentication cookie."""
    clear_session_cookie(response)
    return {"success": True, "message": "Signed out successfully"}


@router.delete("/account", response_model=DeleteAccountResponse)
def delete_authenticated_account(
    payload: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Permanently delete the signed-in user's account, personal data, and safely
    stored uploaded photos. Shared catalogue data is never modified.
    """
    if payload.confirmation_text.strip() != "DELETE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please type DELETE exactly to confirm account deletion.",
        )

    user_email_norm = (current_user.email or "").strip().lower()
    confirm_email_norm = (payload.confirm_email or "").strip().lower()
    if not confirm_email_norm or confirm_email_norm != user_email_norm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The confirmation email does not match your signed-in account.",
        )

    provider = (current_user.auth_provider or "local").strip().lower()
    if provider == "local":
        if not payload.current_password or not verify_password(payload.current_password, current_user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Current password verification failed. Account was not deleted.",
            )

    # Collect only the signed-in user's photo paths before cascading delete
    analysis_rows = (
        db.query(SkinAnalysis.image_file_path)
        .filter(SkinAnalysis.user_id == current_user.id)
        .all()
    )
    safe_photo_paths = []
    skipped_photos = 0
    for (raw_path,) in analysis_rows:
        cleaned = (raw_path or "").strip()
        if not cleaned or cleaned.lower() == "uploads/in-memory":
            continue
        resolved = resolve_safe_upload_path(cleaned)
        if resolved is None:
            skipped_photos += 1
        else:
            safe_photo_paths.append(resolved)

    try:
        # Clean up OTP rows tied to this email (no FK to users.id)
        db.query(EmailOTP).filter(EmailOTP.email == user_email_norm).delete(synchronize_session=False)
        db.delete(current_user)
        db.commit()
    except Exception:
        db.rollback()
        logger.error("Failed to delete user account inside database transaction.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete account due to a server error.",
        )

    # Remove photo files safely only after database deletion commits
    deleted_photos = 0
    for path in safe_photo_paths:
        try:
            if path.is_file():
                path.unlink()
                deleted_photos += 1
            else:
                skipped_photos += 1
        except OSError:
            skipped_photos += 1

    clear_session_cookie(response)
    return DeleteAccountResponse(
        success=True,
        message="Your account and personal data have been permanently deleted.",
        deletedPhotosCount=deleted_photos,
        skippedPhotosCount=skipped_photos,
    )
