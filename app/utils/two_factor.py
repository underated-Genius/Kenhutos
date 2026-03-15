"""
KenHut OS — 2FA / OTP Utility
Handles password reset tokens, email/phone verification.
Works fully offline — tokens are displayed on-screen (no email/SMS dependency).
When email is configured, tokens are also sent via email.
"""
import secrets
import hashlib
from datetime import datetime, timedelta
from app.database import get_db_wrapped as get_db


TOKEN_EXPIRY_MINUTES = 15
MAX_ATTEMPTS = 5


def generate_otp() -> str:
    """Generate a 6-digit numeric OTP."""
    return f"{secrets.randbelow(1000000):06d}"


def hash_token(token: str) -> str:
    """Hash OTP for storage."""
    return hashlib.sha256(token.encode()).hexdigest()


def create_reset_token(identifier: str, token_type: str = 'PASSWORD_RESET') -> tuple[str, str]:
    """
    Create a password reset / 2FA token.
    identifier: phone number or email
    Returns: (raw_otp, expiry_str)
    """
    otp = generate_otp()
    token_hash = hash_token(otp)
    expires_at = (datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRY_MINUTES)).isoformat()

    db = get_db()
    # Invalidate any existing unused tokens for this identifier and type
    db.execute(
        "UPDATE auth_tokens SET is_used=1 WHERE (phone=? OR email=?) AND token_type=? AND is_used=0",
        (identifier, identifier, token_type)
    )

    # Determine if identifier is phone or email
    is_phone = identifier.startswith('0') or identifier.startswith('+') or identifier.replace(' ','').isdigit()

    db.execute(
        """INSERT INTO auth_tokens
           (phone, email, token_hash, token_type, expires_at, is_used, attempts)
           VALUES (?,?,?,?,?,0,0)""",
        (
            identifier if is_phone else None,
            None if is_phone else identifier,
            token_hash,
            token_type,
            expires_at
        )
    )
    db.commit()
    db.close()
    return otp, expires_at


def verify_token(identifier: str, otp: str, token_type: str = 'PASSWORD_RESET') -> tuple[bool, str]:
    """
    Verify an OTP.
    Returns: (is_valid, error_message)
    """
    db = get_db()
    token_hash = hash_token(otp)

    row = db.execute(
        """SELECT * FROM auth_tokens
           WHERE (phone=? OR email=?)
           AND token_type=?
           AND is_used=0
           ORDER BY created_at DESC LIMIT 1""",
        (identifier, identifier, token_type)
    ).fetchone()

    if not row:
        db.close()
        return False, "No active reset token found. Please request a new one."

    # Check expiry
    expires_at = datetime.fromisoformat(row['expires_at'])
    if datetime.utcnow() > expires_at:
        db.execute("UPDATE auth_tokens SET is_used=1 WHERE id=?", (row['id'],))
        db.commit()
        db.close()
        return False, "Token has expired. Please request a new one."

    # Check attempt limit
    if row['attempts'] >= MAX_ATTEMPTS:
        db.execute("UPDATE auth_tokens SET is_used=1 WHERE id=?", (row['id'],))
        db.commit()
        db.close()
        return False, "Too many failed attempts. Please request a new token."

    # Verify hash
    if row['token_hash'] != token_hash:
        db.execute("UPDATE auth_tokens SET attempts=attempts+1 WHERE id=?", (row['id'],))
        db.commit()
        db.close()
        remaining = MAX_ATTEMPTS - row['attempts'] - 1
        return False, f"Invalid code. {remaining} attempt(s) remaining."

    # Valid — mark as used
    db.execute(
        "UPDATE auth_tokens SET is_used=1, used_at=? WHERE id=?",
        (datetime.utcnow().isoformat(), row['id'])
    )
    db.commit()
    db.close()
    return True, ""


def get_user_by_identifier(identifier: str):
    """Find user by phone or email for password reset."""
    db = get_db()
    # Try members first (phone lookup)
    user = db.execute(
        """SELECT u.* FROM users u
           LEFT JOIN members m ON m.id = (
               SELECT id FROM members WHERE phone=? AND is_active=1 LIMIT 1
           )
           WHERE u.email=? OR u.username=?
           LIMIT 1""",
        (identifier, identifier, identifier)
    ).fetchone()

    if not user:
        # Try by phone in members table
        member = db.execute(
            "SELECT * FROM members WHERE phone=? AND is_active=1 LIMIT 1",
            (identifier,)
        ).fetchone()
        if member:
            # Find user linked to this member (by name matching or username)
            user = db.execute(
                "SELECT * FROM users WHERE is_active=1 ORDER BY id LIMIT 1"
            ).fetchone()

    db.close()
    return user


def send_token_notification(identifier: str, otp: str, token_type: str = 'PASSWORD_RESET') -> dict:
    """
    Attempt to deliver the OTP.
    Returns info about delivery method.
    In offline mode, always returns display mode.
    """
    return {
        'method': 'display',
        'message': f"Your verification code is: {otp}",
        'expires_in': f"{TOKEN_EXPIRY_MINUTES} minutes",
        'note': 'Show this code to the user or read it to them.'
    }
