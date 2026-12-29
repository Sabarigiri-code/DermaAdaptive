import smtplib
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.auth import verify_google_id_token
from app.email_service import (
    EmailDeliveryError,
    RecipientNotFoundError,
    SMTPEmailService,
    get_email_service,
)
from app.main import app
from app.models import EmailOTP, User
from tests.conftest import TestingSessionLocal


class FakeEmailService:
    """In-memory test email provider capturing sent OTPs and simulating SMTP failures."""

    def __init__(self):
        self.sent = []
        self.reject_recipients = set()
        self.fail_recipients = set()

    def send_otp_email(self, to_email, otp_code, purpose, expire_minutes=5, recipient_name=None):
        if to_email in self.reject_recipients:
            raise RecipientNotFoundError("Email doesn't exist")
        if to_email in self.fail_recipients:
            raise EmailDeliveryError("SMTP relay temporarily unavailable.")
        self.sent.append({
            "to": to_email,
            "otp": otp_code,
            "purpose": purpose,
            "expire_minutes": expire_minutes,
            "recipient_name": recipient_name,
        })


@pytest.fixture
def fake_mailer():
    mailer = FakeEmailService()
    app.dependency_overrides[get_email_service] = lambda: mailer
    yield mailer
    app.dependency_overrides.pop(get_email_service, None)


# --------------------------------------------------------------------------
# 1. Create Account with Email OTP (Full Flow + Security Checks)
# --------------------------------------------------------------------------
def test_create_account_with_email_otp_success(client, fake_mailer):
    email = "new_reg_user@example.com"
    send_resp = client.post("/api/auth/otp/send", json={
        "email": email,
        "purpose": "register",
        "first_name": "Aarav",
    })
    assert send_resp.status_code == 200, send_resp.text
    assert len(fake_mailer.sent) == 1
    otp_code = fake_mailer.sent[0]["otp"]
    assert len(otp_code) == 6 and otp_code.isdigit()

    # Verify OTP is NEVER stored in plain text in DB
    db = TestingSessionLocal()
    otp_row = db.query(EmailOTP).filter(EmailOTP.email == email).order_by(EmailOTP.id.desc()).first()
    assert otp_row is not None
    assert otp_code not in otp_row.otp_hash
    db.close()

    # Create Account with verified OTP, country-validated mobile, and mandatory terms
    reg_resp = client.post("/api/auth/register/otp", json={
        "firstName": "Aarav",
        "lastName": "Sharma",
        "email": email,
        "countryIso": "IN",
        "mobileNumber": "9876543210",
        "otp": otp_code,
        "emailUpdatesOptIn": True,
        "termsAccepted": True,
    })
    assert reg_resp.status_code == 201, reg_resp.text
    body = reg_resp.json()
    assert body["token"]
    assert body["user"]["email"] == email
    assert body["user"]["full_name"] == "Aarav Sharma"
    assert body["user"]["first_name"] == "Aarav"
    assert body["user"]["last_name"] == "Sharma"
    assert body["user"]["country_code"] == "+91"
    assert body["user"]["mobile_number"] == "+919876543210"
    assert body["user"]["email_verified"] is True
    assert body["user"]["email_updates_opt_in"] is True
    assert body["user"]["terms_accepted"] is True

    # Protected endpoint works with returned Bearer token
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    # OTP cannot be reused after registration
    reuse_resp = client.post("/api/auth/register/otp", json={
        "firstName": "Aarav",
        "lastName": "Sharma",
        "email": "another_user@example.com",
        "countryIso": "IN",
        "mobileNumber": "9876543210",
        "otp": otp_code,
        "termsAccepted": True,
    })
    assert reuse_resp.status_code == 400


def test_create_account_requires_terms_and_valid_country_mobile(client, fake_mailer):
    email = "mobile_check@example.com"
    client.post("/api/auth/otp/send", json={"email": email, "purpose": "register"})
    otp_code = fake_mailer.sent[-1]["otp"]

    # Missing terms acceptance
    no_terms = client.post("/api/auth/register/otp", json={
        "firstName": "Maya",
        "lastName": "Lin",
        "email": email,
        "countryIso": "US",
        "mobileNumber": "4155552671",
        "otp": otp_code,
        "termsAccepted": False,
    })
    assert no_terms.status_code == 400
    assert no_terms.json()["error_code"] == "TERMS_REQUIRED"

    # Invalid mobile number for India (+91 requires 10 digits starting 6-9)
    bad_mobile = client.post("/api/auth/register/otp", json={
        "firstName": "Maya",
        "lastName": "Lin",
        "email": email,
        "countryIso": "IN",
        "mobileNumber": "12345",
        "otp": otp_code,
        "termsAccepted": True,
    })
    assert bad_mobile.status_code == 400
    assert bad_mobile.json()["error_code"] == "INVALID_MOBILE"


# --------------------------------------------------------------------------
# 2. Invalid Email, Rejected Recipient, Delivery Failure, Duplicate Account
# --------------------------------------------------------------------------
def test_invalid_email_rejected(client, fake_mailer):
    resp = client.post("/api/auth/otp/send", json={"email": "not-an-email", "purpose": "register"})
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "INVALID_EMAIL"
    assert len(fake_mailer.sent) == 0


def test_rejected_recipient_returns_email_does_not_exist(client, fake_mailer):
    bad_email = "ghost_mailbox@example.com"
    fake_mailer.reject_recipients.add(bad_email)

    resp = client.post("/api/auth/otp/send", json={"email": bad_email, "purpose": "register"})
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Email doesn't exist"
    assert resp.json()["error_code"] == "EMAIL_DOES_NOT_EXIST"

    # Ensure failed delivery never persisted an OTP record
    db = TestingSessionLocal()
    assert db.query(EmailOTP).filter(EmailOTP.email == bad_email).count() == 0
    db.close()


def test_smtp_delivery_failure_returns_error_and_no_otp_stored(client, fake_mailer):
    flaky_email = "relay_down@example.com"
    fake_mailer.fail_recipients.add(flaky_email)

    resp = client.post("/api/auth/otp/send", json={"email": flaky_email, "purpose": "email_auth"})
    assert resp.status_code == 502
    assert resp.json()["error_code"] == "EMAIL_DELIVERY_FAILED"

    db = TestingSessionLocal()
    assert db.query(EmailOTP).filter(EmailOTP.email == flaky_email).count() == 0
    db.close()


def test_smtp_service_maps_550_recipient_refused_to_recipient_not_found(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-secret")
    monkeypatch.setenv("SMTP_CHECK_MX", "false")

    fake_smtp = MagicMock()
    fake_smtp.__enter__.return_value = fake_smtp
    fake_smtp.send_message.side_effect = smtplib.SMTPRecipientsRefused({
        "nobody@example.com": (550, b"5.1.1 The email account that you tried to reach does not exist.")
    })

    with patch("app.email_service.smtplib.SMTP", return_value=fake_smtp):
        service = SMTPEmailService()
        with pytest.raises(RecipientNotFoundError):
            service.send_otp_email("nobody@example.com", "123456", "register")


def test_duplicate_account_prevented(client, fake_mailer):
    email = "dup_user@example.com"
    client.post("/api/auth/otp/send", json={"email": email, "purpose": "register"})
    otp_code = fake_mailer.sent[-1]["otp"]

    first = client.post("/api/auth/register/otp", json={
        "firstName": "First",
        "lastName": "User",
        "email": email,
        "countryIso": "US",
        "mobileNumber": "4155552671",
        "otp": otp_code,
        "termsAccepted": True,
    })
    assert first.status_code == 201

    # Sending registration OTP for an already-registered email is blocked with 409
    dup_send = client.post("/api/auth/otp/send", json={"email": email, "purpose": "register"})
    assert dup_send.status_code == 409
    assert dup_send.json()["error_code"] == "EMAIL_ALREADY_REGISTERED"


# --------------------------------------------------------------------------
# 3. Expired OTP, Incorrect OTP + Attempt Limits, Resend Cooldown
# --------------------------------------------------------------------------
def test_expired_otp_rejected(client, fake_mailer):
    email = "expired_otp@example.com"
    client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    otp_code = fake_mailer.sent[-1]["otp"]

    db = TestingSessionLocal()
    otp_row = db.query(EmailOTP).filter(EmailOTP.email == email).order_by(EmailOTP.id.desc()).first()
    otp_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db.commit()
    db.close()

    resp = client.post("/api/auth/otp/verify", json={"email": email, "otp": otp_code, "purpose": "email_auth"})
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "OTP_EXPIRED"


def test_incorrect_otp_and_attempt_limit(client, fake_mailer):
    email = "brute_force@example.com"
    client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    real_otp = fake_mailer.sent[-1]["otp"]
    wrong_otp = "000000" if real_otp != "000000" else "999999"

    for idx in range(5):
        resp = client.post("/api/auth/otp/verify", json={"email": email, "otp": wrong_otp, "purpose": "email_auth"})
        assert resp.status_code == 400
        assert resp.json()["error_code"] == "OTP_INVALID"
        assert resp.json()["attempts_remaining"] == 4 - idx

    # On 6th attempt (even with the real OTP), the code is locked out
    locked = client.post("/api/auth/otp/verify", json={"email": email, "otp": real_otp, "purpose": "email_auth"})
    assert locked.status_code == 400
    assert locked.json()["error_code"] == "OTP_NOT_FOUND"


def test_resend_otp_cooldown_and_old_code_invalidation(client, fake_mailer):
    email = "resend_user@example.com"
    r1 = client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    assert r1.status_code == 200
    old_otp = fake_mailer.sent[-1]["otp"]

    # Immediate resend hits cooldown
    r_cooldown = client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    assert r_cooldown.status_code == 429
    assert r_cooldown.json()["error_code"] == "OTP_COOLDOWN"

    # Simulate cooldown elapsed
    db = TestingSessionLocal()
    otp_row = db.query(EmailOTP).filter(EmailOTP.email == email).order_by(EmailOTP.id.desc()).first()
    otp_row.resend_available_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    db.close()

    r2 = client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    assert r2.status_code == 200
    new_otp = fake_mailer.sent[-1]["otp"]

    # Old OTP is invalidated (unless randomly identical, test when different)
    if new_otp != old_otp:
        old_try = client.post("/api/auth/otp/verify", json={"email": email, "otp": old_otp, "purpose": "email_auth"})
        assert old_try.status_code == 400

    ok_try = client.post("/api/auth/otp/verify", json={"email": email, "otp": new_otp, "purpose": "email_auth"})
    assert ok_try.status_code == 200
    assert ok_try.json()["verified"] is True


# --------------------------------------------------------------------------
# 4. Continue with Email OTP (New User Onboarding + Existing User Login)
# --------------------------------------------------------------------------
def test_continue_with_email_new_then_existing_user(client, fake_mailer):
    email = "continue_email@example.com"

    # Step 1: New user requests Email OTP
    s1 = client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    assert s1.status_code == 200
    assert s1.json()["account_exists"] is False
    otp1 = fake_mailer.sent[-1]["otp"]

    # Step 2: Verify OTP -> returns verification_token for onboarding
    v1 = client.post("/api/auth/otp/verify", json={"email": email, "otp": otp1, "purpose": "email_auth"})
    assert v1.status_code == 200
    v1_data = v1.json()
    assert v1_data["verified"] is True
    assert v1_data["account_exists"] is False
    assert v1_data["verification_token"]

    # Step 3: Complete account creation
    reg = client.post("/api/auth/register/otp", json={
        "firstName": "Priya",
        "lastName": "Nair",
        "email": email,
        "countryIso": "IN",
        "mobileNumber": "9123456789",
        "verificationToken": v1_data["verification_token"],
        "emailUpdatesOptIn": False,
        "termsAccepted": True,
    })
    assert reg.status_code == 201

    # Clear resend cooldown for next login test
    db = TestingSessionLocal()
    otp_row = db.query(EmailOTP).filter(EmailOTP.email == email).order_by(EmailOTP.id.desc()).first()
    otp_row.resend_available_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    db.close()

    # Step 4: Existing user signs in via Continue with Email
    s2 = client.post("/api/auth/otp/send", json={"email": email, "purpose": "email_auth"})
    assert s2.status_code == 200
    assert s2.json()["account_exists"] is True
    otp2 = fake_mailer.sent[-1]["otp"]

    v2 = client.post("/api/auth/otp/verify", json={"email": email, "otp": otp2, "purpose": "email_auth"})
    assert v2.status_code == 200
    v2_data = v2.json()
    assert v2_data["verified"] is True
    assert v2_data["account_exists"] is True
    assert v2_data["auth"]["token"]
    assert v2_data["auth"]["user"]["email"] == email


# --------------------------------------------------------------------------
# 5. Continue with Google OAuth 2.0 (Redirect, State CSRF, ID Token Validation)
# --------------------------------------------------------------------------
def test_google_oauth_login_redirect_and_callback(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "http://testserver/api/auth/google/callback")

    # 1. Start OAuth flow -> redirects to Google's official consent/account picker
    login_redirect = client.get("/api/auth/google/login", follow_redirects=False)
    assert login_redirect.status_code == 302
    loc = login_redirect.headers["location"]
    assert loc.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "prompt=select_account" in loc
    assert "test-client-id.apps.googleusercontent.com" in loc

    # Extract state from redirect location
    from urllib.parse import urlparse, parse_qs
    state_val = parse_qs(urlparse(loc).query)["state"][0]

    # 2. Tampered state fails CSRF verification (and clears state cookie)
    bad_cb = client.get("/api/auth/google/callback?code=fake&state=wrong-state", follow_redirects=False)
    assert bad_cb.status_code == 302
    assert "oauth_error=" in bad_cb.headers["location"]

    # Start a fresh OAuth login for the valid callback check
    login_redirect_2 = client.get("/api/auth/google/login", follow_redirects=False)
    assert login_redirect_2.status_code == 302
    state_val = parse_qs(urlparse(login_redirect_2.headers["location"]).query)["state"][0]

    # 3. Valid callback exchanges code, verifies ID token on backend, creates account & sets cookie
    mock_token_resp = MagicMock()
    mock_token_resp.status_code = 200
    mock_token_resp.json.return_value = {"id_token": "mock.google.id.token"}

    mock_http_client = MagicMock()
    mock_http_client.__enter__.return_value = mock_http_client
    mock_http_client.post.return_value = mock_token_resp

    google_claims = {
        "iss": "https://accounts.google.com",
        "aud": "test-client-id.apps.googleusercontent.com",
        "sub": "google-sub-123456",
        "email": "google_user@gmail.com",
        "email_verified": True,
        "given_name": "Elena",
        "family_name": "Vance",
        "name": "Elena Vance",
        "picture": "https://lh3.googleusercontent.com/a/avatar.png",
    }

    with patch("app.auth_routes.httpx.Client", return_value=mock_http_client), \
         patch("app.auth.google_id_token.verify_oauth2_token", return_value=google_claims):
        cb_resp = client.get(
            f"/api/auth/google/callback?code=auth-code-123&state={state_val}",
            follow_redirects=False,
        )

    assert cb_resp.status_code == 302
    assert cb_resp.headers["location"] == "/login.html?google_success=1"

    # Session endpoint exchanges HttpOnly cookie for JWT + UserResponse
    session_resp = client.get("/api/auth/session")
    assert session_resp.status_code == 200
    s_data = session_resp.json()
    assert s_data["user"]["email"] == "google_user@gmail.com"
    assert s_data["user"]["auth_provider"] == "google"
    assert s_data["user"]["email_verified"] is True

    # Existing user logging in again with Google reuses same User row
    with patch("app.auth.google_id_token.verify_oauth2_token", return_value=google_claims):
        post_resp = client.post("/api/auth/google", json={"id_token": "mock.google.id.token"})
    assert post_resp.status_code == 200
    assert post_resp.json()["user"]["id"] == s_data["user"]["id"]


def test_google_id_token_rejects_unverified_or_invalid_token(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")

    with patch("app.auth.google_id_token.verify_oauth2_token", side_effect=ValueError("Bad signature")):
        bad_sig = client.post("/api/auth/google", json={"id_token": "tampered.token.value"})
        assert bad_sig.status_code == 401

    unverified_claims = {
        "iss": "https://accounts.google.com",
        "sub": "sub-999",
        "email": "unverified@gmail.com",
        "email_verified": False,
    }
    with patch("app.auth.google_id_token.verify_oauth2_token", return_value=unverified_claims):
        unverified = client.post("/api/auth/google", json={"id_token": "unverified.token.value"})
        assert unverified.status_code == 400


def test_protected_endpoint_requires_authentication(client):
    client.post("/api/auth/logout")
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
    profile_resp = client.get("/api/profile")
    assert profile_resp.status_code == 401
