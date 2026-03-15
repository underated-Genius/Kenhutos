"""
Simple in-memory rate limiter for KenHut OS.
Protects login endpoint from brute-force attacks.
No external dependencies - uses Python standard library only.
"""
import time
import threading
from collections import defaultdict
from flask import request, abort, jsonify

# Thread-safe store: ip -> list of attempt timestamps
_attempts = defaultdict(list)
_lock = threading.Lock()

# Config
MAX_ATTEMPTS = 10        # max attempts per window
WINDOW_SECONDS = 300     # 5 minutes
LOCKOUT_SECONDS = 900    # 15 minute lockout after max attempts


def _clean_old(ip: str):
    """Remove attempts older than the window."""
    cutoff = time.time() - WINDOW_SECONDS
    _attempts[ip] = [t for t in _attempts[ip] if t > cutoff]


def check_rate_limit(ip: str) -> tuple[bool, int]:
    """
    Returns (allowed, seconds_remaining).
    allowed=False means the request should be blocked.
    """
    with _lock:
        _clean_old(ip)
        attempts = _attempts[ip]
        
        if len(attempts) >= MAX_ATTEMPTS:
            # Check if still in lockout
            oldest_locked = attempts[-MAX_ATTEMPTS]
            unlock_at = oldest_locked + LOCKOUT_SECONDS
            remaining = int(unlock_at - time.time())
            if remaining > 0:
                return False, remaining
            # Lockout expired
            _attempts[ip] = []
        
        return True, 0


def record_attempt(ip: str):
    """Record a failed login attempt."""
    with _lock:
        _attempts[ip].append(time.time())


def clear_attempts(ip: str):
    """Clear attempts on successful login."""
    with _lock:
        _attempts[ip] = []


def get_client_ip() -> str:
    """Get the real client IP, respecting proxies."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    if request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    return request.remote_addr or '0.0.0.0'
