import html
import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Optional

import dns.resolver

logger = logging.getLogger("derma.email")


class EmailServiceError(Exception):
    """Base exception for email validation and delivery failures."""


class EmailServiceNotConfiguredError(EmailServiceError):
    """Raised when SMTP settings are missing or left as template placeholders."""


class RecipientNotFoundError(EmailServiceError):
    """Raised when the email provider or DNS rejects the recipient as non-existent."""


class EmailDeliveryError(EmailServiceError):
    """Raised when sending fails for reasons other than a missing mailbox."""


_PLACEHOLDER_VALUES = {
    "",
    "your-email@gmail.com",
    "your-app-password",
    "changeme",
    "example@example.com",
}

_RECIPIENT_MISSING_CODES = {511, 512, 550, 551, 553}
_RECIPIENT_MISSING_PHRASES = (
    "5.1.1",
    "5.1.2",
    "user unknown",
    "unknown user",
    "no such user",
    "does not exist",
    "doesn't exist",
    "mailbox not found",
    "mailbox unavailable",
    "recipient address rejected",
    "invalid recipient",
    "invalid address",
    "address not found",
    "no mailbox here",
    "account does not exist",
    "undeliverable",
)


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def is_smtp_configured() -> bool:
    host = (os.getenv("SMTP_HOST") or "").strip()
    user = (os.getenv("SMTP_USER") or "").strip()
    password = (os.getenv("SMTP_PASSWORD") or "").strip()
    return (
        host.lower() not in _PLACEHOLDER_VALUES
        and user.lower() not in _PLACEHOLDER_VALUES
        and password.lower() not in _PLACEHOLDER_VALUES
    )


def _decode_smtp_error(err: object) -> str:
    if isinstance(err, bytes):
        return err.decode("utf-8", errors="ignore").lower()
    return str(err or "").lower()


def _is_recipient_missing(code: Optional[int], message: str) -> bool:
    lowered = message.lower()
    if any(phrase in lowered for phrase in _RECIPIENT_MISSING_PHRASES):
        return True
    if code in _RECIPIENT_MISSING_CODES and (
        "recipient" in lowered or "user" in lowered or "mailbox" in lowered or "address" in lowered or "domain" in lowered
    ):
        return True
    return False


def check_domain_mx(domain: str) -> None:
    """Verify that the email domain has MX (or fallback A) records when enabled."""
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=3.0)
        if len(answers) > 0:
            return
    except dns.resolver.NXDOMAIN as exc:
        raise RecipientNotFoundError("Email doesn't exist") from exc
    except dns.resolver.NoAnswer:
        pass
    except (dns.resolver.Timeout, dns.resolver.NoNameservers, Exception):
        # Transient DNS failure: let SMTP server perform authoritative delivery check
        return

    try:
        a_answers = dns.resolver.resolve(domain, "A", lifetime=3.0)
        if len(a_answers) > 0:
            return
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer) as exc:
        raise RecipientNotFoundError("Email doesn't exist") from exc
    except Exception:
        return

    raise RecipientNotFoundError("Email doesn't exist")


class SMTPEmailService:
    """Sends real OTP verification emails via configured SMTP provider."""

    def send_otp_email(
        self,
        to_email: str,
        otp_code: str,
        purpose: str,
        expire_minutes: int = 5,
        recipient_name: Optional[str] = None,
    ) -> None:
        if not is_smtp_configured():
            raise EmailServiceNotConfiguredError(
                "Email delivery service is not configured. Set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD in .env."
            )

        domain = to_email.split("@", 1)[1]
        if _env_bool("SMTP_CHECK_MX", True):
            check_domain_mx(domain)

        host = os.getenv("SMTP_HOST", "").strip()
        port = int(os.getenv("SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER", "").strip()
        password = os.getenv("SMTP_PASSWORD", "").strip()
        from_email = (os.getenv("SMTP_FROM_EMAIL") or user).strip()
        from_name = (os.getenv("SMTP_FROM_NAME") or "DermaAdaptive Security").strip()
        use_ssl = _env_bool("SMTP_USE_SSL", port == 465)
        use_tls = _env_bool("SMTP_USE_TLS", not use_ssl)

        safe_name = html.escape(recipient_name.strip()) if recipient_name and recipient_name.strip() else "there"
        action_label = "Create Your DermaAdaptive Account" if purpose == "register" else "Sign In to DermaAdaptive"

        msg = EmailMessage()
        msg["Subject"] = f"Your DermaAdaptive Verification Code ({action_label})"
        msg["From"] = f"{from_name} <{from_email}>"
        msg["To"] = to_email

        plain_body = (
            f"Hello {recipient_name or 'there'},\n\n"
            f"Use the following 6-digit verification code to {action_label.lower()}:\n\n"
            f"    {otp_code}\n\n"
            f"This code expires in {expire_minutes} minutes. Do not share this code with anyone.\n"
            f"If you did not request this code, you can safely ignore this email.\n"
        )
        html_body = f"""
        <div style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 520px; margin: 0 auto; background: #0d121c; color: #f8fafc; padding: 28px; border-radius: 16px; border: 1px solid #1e293b;">
          <h2 style="margin: 0 0 8px 0; color: #10b981; font-size: 20px;">DermaAdaptive</h2>
          <p style="margin: 0 0 18px 0; color: #94a3b8; font-size: 14px;">{html.escape(action_label)}</p>
          <p style="margin: 0 0 16px 0; font-size: 15px; line-height: 1.5;">Hello {safe_name},</p>
          <p style="margin: 0 0 18px 0; font-size: 14px; color: #cbd5e1; line-height: 1.5;">
            Enter this verification code to verify your email address:
          </p>
          <div style="background: #141b29; border: 1px solid rgba(16,185,129,0.4); border-radius: 12px; padding: 18px; text-align: center; margin-bottom: 18px;">
            <span style="font-size: 30px; font-weight: 800; letter-spacing: 8px; color: #ffffff; font-family: monospace;">{html.escape(otp_code)}</span>
          </div>
          <p style="margin: 0 0 8px 0; font-size: 13px; color: #94a3b8;">
            This code expires in <strong>{expire_minutes} minutes</strong> and can only be used once.
          </p>
          <p style="margin: 0; font-size: 12px; color: #64748b;">
            If you didn't request this verification, you can safely ignore this message.
          </p>
        </div>
        """

        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")

        try:
            if use_ssl:
                with smtplib.SMTP_SSL(host, port, timeout=12) as server:
                    server.login(user, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=12) as server:
                    server.ehlo()
                    if use_tls:
                        server.starttls()
                        server.ehlo()
                    server.login(user, password)
                    server.send_message(msg)
        except smtplib.SMTPRecipientsRefused as exc:
            for _, (code, resp) in exc.recipients.items():
                if _is_recipient_missing(code, _decode_smtp_error(resp)):
                    raise RecipientNotFoundError("Email doesn't exist") from exc
            raise EmailDeliveryError("Recipient email was rejected by the mail server.") from exc
        except smtplib.SMTPAuthenticationError as exc:
            logger.error("SMTP authentication failed for configured mail provider.")
            raise EmailDeliveryError("Email provider authentication failed. Please contact support.") from exc
        except smtplib.SMTPResponseException as exc:
            err_text = _decode_smtp_error(exc.smtp_error)
            if _is_recipient_missing(exc.smtp_code, err_text):
                raise RecipientNotFoundError("Email doesn't exist") from exc
            logger.error("SMTP error code %s while sending verification email.", exc.smtp_code)
            raise EmailDeliveryError("Failed to deliver verification email. Please try again.") from exc
        except (smtplib.SMTPException, OSError, TimeoutError) as exc:
            logger.error("SMTP transport failure (%s) while sending verification email.", type(exc).__name__)
            raise EmailDeliveryError("Could not reach email provider. Please try again shortly.") from exc


def get_email_service() -> SMTPEmailService:
    """FastAPI dependency returning the configured email service."""
    return SMTPEmailService()
