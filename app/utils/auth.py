"""
KenHut OS — Authentication Utilities
Uses Werkzeug password hashing + Flask sessions
"""
from werkzeug.security import generate_password_hash, check_password_hash
from flask import session, g
from functools import wraps
from app.database import get_db_wrapped as get_db

ROLES = ['ADMIN', 'CHURCH_STAFF', 'SCHOOL_HEAD', 'TEACHER', 'MEMBER', 'PARENT']

def hash_password(password: str) -> str:
    return generate_password_hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return check_password_hash(hashed, password)

def login_user(user_id: int):
    session.permanent = True
    session['user_id'] = user_id

def logout_user():
    session.clear()

def get_current_user():
    if 'user_id' not in session:
        return None
    db = get_db()
    user = db.execute(
        "SELECT * FROM users WHERE id = ? AND is_active = 1",
        (session['user_id'],)
    ).fetchone()
    db.close()
    return user

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        from flask import redirect, url_for
        user = get_current_user()
        if not user:
            return redirect('/auth/login')
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        from flask import redirect
        user = get_current_user()
        if not user or user['role'] != 'ADMIN':
            return redirect('/')
        return f(*args, **kwargs)
    return decorated

def staff_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        from flask import redirect
        user = get_current_user()
        if not user or user['role'] not in ('ADMIN', 'CHURCH_STAFF', 'SCHOOL_HEAD', 'TEACHER'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated

def user_initials(full_name: str) -> str:
    parts = full_name.strip().split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return full_name[:2].upper()

def user_can_access_church(role: str) -> bool:
    return role in ('SUPER_ADMIN','ADMIN','CHURCH_TREASURER','CHURCH_BOARD_MEMBER','DEVELOPMENT_OFFICER','CHURCH_STAFF','MEMBER')

def user_can_access_school(role: str) -> bool:
    return role in ('SUPER_ADMIN','ADMIN','SCHOOL_BURSAR','SCHOOL_HEAD','TEACHER','PARENT')

def is_admin(role: str) -> bool:
    return role in ('ADMIN', 'SUPER_ADMIN')

def is_staff(role: str) -> bool:
    return role in ('SUPER_ADMIN','ADMIN','CHURCH_TREASURER','CHURCH_STAFF','SCHOOL_BURSAR','SCHOOL_HEAD','TEACHER')


def is_church_treasurer(role: str) -> bool:
    return role in ('SUPER_ADMIN', 'CHURCH_TREASURER')

def is_school_bursar(role: str) -> bool:
    return role in ('SUPER_ADMIN', 'SCHOOL_BURSAR')

def is_super_admin(role: str) -> bool:
    return role == 'SUPER_ADMIN'

def church_staff_required(f):
    """Decorator for routes requiring church staff access."""
    from functools import wraps
    from flask import session, redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user['role'] not in ('SUPER_ADMIN','ADMIN','CHURCH_TREASURER','CHURCH_STAFF'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated

def school_finance_required(f):
    """Decorator for routes requiring school bursar access."""
    from functools import wraps
    from flask import session, redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user['role'] not in ('SUPER_ADMIN','SCHOOL_BURSAR'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated

def treasurer_view_required(f):
    """Allows church treasurer VIEW access to school reports."""
    from functools import wraps
    from flask import redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user['role'] not in ('SUPER_ADMIN','CHURCH_TREASURER'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated

def super_admin_required(f):
    """Only SUPER_ADMIN — who watches the watcher."""
    from functools import wraps
    from flask import redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user['role'] != 'SUPER_ADMIN':
            return redirect('/')
        return f(*args, **kwargs)
    return decorated


def board_required(f):
    """Decorator for routes requiring church board access."""
    from functools import wraps
    from flask import redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user['role'] not in ('SUPER_ADMIN','ADMIN','CHURCH_TREASURER','CHURCH_BOARD_MEMBER','CHURCH_STAFF'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated

def development_required(f):
    """Decorator for development department routes."""
    from functools import wraps
    from flask import redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user['role'] not in ('SUPER_ADMIN','ADMIN','DEVELOPMENT_OFFICER','CHURCH_TREASURER','CHURCH_BOARD_MEMBER'):
            return redirect('/')
        return f(*args, **kwargs)
    return decorated
