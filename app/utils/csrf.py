"""
CSRF Protection for KenHut OS
Implements double-submit cookie pattern using Flask's session.
No external dependencies required.
"""
import secrets
import hmac
import hashlib
from flask import session, request, abort
from functools import wraps


def generate_csrf_token() -> str:
    """Generate and store a CSRF token in the session."""
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    return session['csrf_token']


def validate_csrf_token() -> bool:
    """Validate the CSRF token from the submitted form."""
    token = session.get('csrf_token')
    form_token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken')
    if not token or not form_token:
        return False
    return hmac.compare_digest(token, form_token)


def csrf_protect(f):
    """Decorator that enforces CSRF validation on POST requests."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.method == 'POST':
            if not validate_csrf_token():
                abort(403)
        return f(*args, **kwargs)
    return decorated
