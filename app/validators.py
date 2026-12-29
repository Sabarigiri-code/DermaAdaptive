from typing import Dict, List, Tuple
import phonenumbers
from email_validator import EmailNotValidError, validate_email

SUPPORTED_COUNTRIES: List[Dict[str, str]] = [
    {"iso": "IN", "name": "India", "dial_code": "+91", "example": "9876543210"},
    {"iso": "US", "name": "United States", "dial_code": "+1", "example": "4155552671"},
    {"iso": "GB", "name": "United Kingdom", "dial_code": "+44", "example": "7911123456"},
    {"iso": "CA", "name": "Canada", "dial_code": "+1", "example": "4165550199"},
    {"iso": "AU", "name": "Australia", "dial_code": "+61", "example": "412345678"},
    {"iso": "SG", "name": "Singapore", "dial_code": "+65", "example": "81234567"},
    {"iso": "AE", "name": "United Arab Emirates", "dial_code": "+971", "example": "501234567"},
    {"iso": "DE", "name": "Germany", "dial_code": "+49", "example": "15123456789"},
    {"iso": "FR", "name": "France", "dial_code": "+33", "example": "612345678"},
    {"iso": "JP", "name": "Japan", "dial_code": "+81", "example": "9012345678"},
    {"iso": "KR", "name": "South Korea", "dial_code": "+82", "example": "1012345678"},
    {"iso": "MY", "name": "Malaysia", "dial_code": "+60", "example": "123456789"},
    {"iso": "SA", "name": "Saudi Arabia", "dial_code": "+966", "example": "501234567"},
    {"iso": "BR", "name": "Brazil", "dial_code": "+55", "example": "11912345678"},
]

COUNTRY_BY_ISO: Dict[str, Dict[str, str]] = {c["iso"]: c for c in SUPPORTED_COUNTRIES}


def validate_email_address(raw_email: str) -> str:
    """Validate email syntax and return a normalized lowercase email address."""
    candidate = (raw_email or "").strip()
    if not candidate:
        raise ValueError("Email address is required.")
    try:
        info = validate_email(candidate, check_deliverability=False)
        return info.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError("Please enter a valid email address.") from exc


def validate_mobile_for_country(country_iso: str, mobile_number: str) -> Tuple[str, str]:
    """Validate a mobile number against the selected country using libphonenumber.

    Returns (dial_code, e164_mobile_number).
    """
    iso = (country_iso or "").strip().upper()
    country = COUNTRY_BY_ISO.get(iso)
    if not country:
        raise ValueError("Please select a valid country code.")

    raw = (mobile_number or "").strip()
    if not raw:
        raise ValueError("Mobile number is required.")

    cleaned = "".join(ch for ch in raw if ch.isdigit() or ch == "+")
    if not cleaned:
        raise ValueError(f"Please enter a valid mobile number for {country['name']} ({country['dial_code']}).")

    # Reject local digits that accidentally contain non-numeric garbage
    allowed_chars = set("0123456789+-() .")
    if any(ch not in allowed_chars for ch in raw):
        raise ValueError(f"Mobile number contains invalid characters for {country['name']}.")

    try:
        parsed = phonenumbers.parse(cleaned, iso)
    except phonenumbers.NumberParseException as exc:
        raise ValueError(
            f"Please enter a valid mobile number for {country['name']} ({country['dial_code']})."
        ) from exc

    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        raise ValueError(
            f"Invalid mobile number for {country['name']} ({country['dial_code']}). Example: {country['example']}"
        )

    expected_cc = phonenumbers.country_code_for_region(iso)
    if parsed.country_code != expected_cc:
        raise ValueError(
            f"Mobile number does not match selected country {country['name']} ({country['dial_code']})."
        )

    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    return country["dial_code"], e164
