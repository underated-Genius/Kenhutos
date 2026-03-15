"""
KenHut OS — Input Validators
Server-side validation for all form inputs.
"""
import re
from datetime import date


def validate_phone(phone: str) -> tuple[bool, str]:
    """Validate Kenyan phone number."""
    if not phone:
        return True, ""  # Optional field
    clean = re.sub(r'\s+', '', phone)
    # Kenyan formats: 07XX XXXXXX, 01XX XXXXXX, +2547XX XXXXXX
    pattern = r'^(0[17]\d{8}|\+2547\d{8}|2547\d{8})$'
    if not re.match(pattern, clean):
        return False, f"Invalid phone number format: {phone}. Use format: 0722XXXXXX"
    return True, ""


def validate_amount(amount_str: str, allow_zero: bool = False) -> tuple[bool, str, float]:
    """Validate monetary amount."""
    try:
        amount = float(amount_str)
        if amount < 0:
            return False, "Amount cannot be negative", 0.0
        if not allow_zero and amount == 0:
            return False, "Amount must be greater than zero", 0.0
        if amount > 10_000_000:  # 10M KES max
            return False, "Amount exceeds maximum allowed (KES 10,000,000)", 0.0
        return True, "", round(amount, 2)
    except (ValueError, TypeError):
        return False, f"Invalid amount: {amount_str}", 0.0


def validate_date_str(date_str: str, max_future_days: int = 0,
                      required: bool = True) -> tuple[bool, str]:
    """Validate ISO date string."""
    if not date_str:
        if required:
            return False, "Date is required"
        return True, ""
    try:
        d = date.fromisoformat(date_str[:10])
        if max_future_days == 0 and d > date.today():
            return False, "Date cannot be in the future"
        return True, ""
    except ValueError:
        return False, f"Invalid date format: {date_str}"


def validate_name(name: str, field: str = "Name", min_len: int = 2) -> tuple[bool, str]:
    """Validate a person's name."""
    if not name or not name.strip():
        return False, f"{field} is required"
    if len(name.strip()) < min_len:
        return False, f"{field} must be at least {min_len} characters"
    if len(name.strip()) > 100:
        return False, f"{field} must not exceed 100 characters"
    # Allow letters, spaces, hyphens, apostrophes (Kenyan names)
    if not re.match(r"^[A-Za-z\s\-'\.]+$", name.strip()):
        return False, f"{field} contains invalid characters"
    return True, ""


def validate_password(password: str) -> tuple[bool, str]:
    """Validate password strength."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    return True, ""


def validate_nemis(nemis: str) -> tuple[bool, str]:
    """Validate Kenya NEMIS number format."""
    if not nemis:
        return True, ""
    # NEMIS: typically numeric, 10-12 digits
    if not re.match(r'^\d{8,15}$', nemis.strip()):
        return False, f"Invalid NEMIS number format: {nemis}"
    return True, ""


def validate_tsc(tsc: str) -> tuple[bool, str]:
    """Validate TSC number format."""
    if not tsc:
        return True, ""
    if not re.match(r'^TSC\d{5,8}$', tsc.strip().upper()):
        return False, f"TSC number should be in format TSC12345"
    return True, ""


def collect_errors(*validation_results) -> list[str]:
    """Collect all validation error messages."""
    errors = []
    for valid, msg, *_ in validation_results:
        if not valid and msg:
            errors.append(msg)
    return errors
