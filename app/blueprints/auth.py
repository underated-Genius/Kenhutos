from flask import Blueprint, render_template, request, redirect, session, current_app
from app.database import get_db_wrapped as get_db
from app.utils.auth import verify_password, login_user, logout_user, get_current_user
from app.utils.rate_limit import check_rate_limit, record_attempt, clear_attempts, get_client_ip
from app.utils.audit import log_action
from datetime import datetime

bp = Blueprint('auth', __name__, url_prefix='/auth')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET' and get_current_user():
        return redirect('/')

    error = None

    if request.method == 'POST':
        ip = get_client_ip()

        # Rate limiting check
        allowed, wait_seconds = check_rate_limit(ip)
        if not allowed:
            minutes = wait_seconds // 60
            error = f"Too many failed attempts. Please wait {minutes} minute(s) before trying again."
            current_app.logger.warning(f"Rate limited login attempt from {ip}")
            return render_template('auth/login.html',
                error=error, settings=current_app.config), 429

        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            error = "Please enter both username and password."
        else:
            db = get_db()
            user = db.execute(
                "SELECT * FROM users WHERE (username = ? OR email = ?) AND is_active = 1",
                (username, username)
            ).fetchone()
            db.close()

            if user and verify_password(password, user['password_hash']):
                clear_attempts(ip)
                login_user(user['id'])
                # Record login in audit log
                db2 = get_db()
                db2.execute(
                    "UPDATE users SET last_login = ? WHERE id = ?",
                    (datetime.utcnow().isoformat(), user['id'])
                )
                db2.commit()
                try:
                    log_action(db2, 'LOGIN', 'user', user['id'],
                               f"Login from {ip}", user['id'])
                except Exception:
                    pass
                db2.close()
                current_app.logger.info(f"Login: {username} from {ip}")
                return redirect('/')
            else:
                record_attempt(ip)
                error = "Invalid username or password. Please try again."
                current_app.logger.warning(f"Failed login: '{username}' from {ip}")

    return render_template('auth/login.html',
        error=error, settings=current_app.config), (401 if error else 200)


@bp.route('/logout')
def logout():
    user = get_current_user()
    if user:
        db = get_db()
        try:
            log_action(db, 'LOGOUT', 'user', user['id'],
                       f"Logout from {get_client_ip()}", user['id'])
        except Exception:
            pass
        db.close()
        current_app.logger.info(f"Logout: {user['username']}")
    logout_user()
    return redirect('/auth/login')


# ── FORGOT PASSWORD (2FA OTP flow) ────────────────────────────────────────────
@bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    from flask import render_template, request, redirect, session, current_app
    from app.utils.two_factor import create_reset_token, send_token_notification
    from app.database import get_db_wrapped as get_db

    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        if not identifier:
            return render_template('auth/forgot_password.html', error='Please enter your phone, email or username.')

        # Find if user/member exists
        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE (username=? OR email=?) AND is_active=1 LIMIT 1",
            (identifier, identifier)
        ).fetchone()
        if not user:
            # Try by member phone
            member = db.execute(
                "SELECT m.*, u.id as user_id FROM members m LEFT JOIN users u ON u.username LIKE '%' || LOWER(m.last_name) || '%' WHERE m.phone=? AND m.is_active=1 LIMIT 1",
                (identifier,)
            ).fetchone()
        db.close()

        # Always show success to prevent enumeration
        otp, expires_at = create_reset_token(identifier)
        delivery = send_token_notification(identifier, otp)

        # Store identifier in session for next step
        session['reset_identifier'] = identifier
        session['reset_otp_display'] = otp  # In production, remove this (send via SMS/email)
        session['reset_expires'] = expires_at

        return render_template('auth/verify_token.html',
            identifier=identifier,
            otp_display=otp,  # Show on screen for offline systems
            expires_at=expires_at,
            delivery=delivery)

    return render_template('auth/forgot_password.html')


@bp.route('/verify-token', methods=['POST'])
def verify_token_route():
    from flask import render_template, request, redirect, session
    from app.utils.two_factor import verify_token

    identifier = session.get('reset_identifier', '')
    otp_entered = request.form.get('otp', '').strip()

    if not identifier or not otp_entered:
        return redirect('/auth/forgot-password')

    valid, error = verify_token(identifier, otp_entered)
    if not valid:
        otp_display = session.get('reset_otp_display', '')
        return render_template('auth/verify_token.html',
            identifier=identifier, error=error,
            otp_display=otp_display)

    # OTP valid → allow password change
    session['reset_verified'] = True
    return redirect('/auth/reset-password')


@bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    from flask import render_template, request, redirect, session
    from app.utils.validators import validate_password
    from app.database import get_db_wrapped as get_db

    if not session.get('reset_verified'):
        return redirect('/auth/forgot-password')

    identifier = session.get('reset_identifier', '')
    error = None

    if request.method == 'POST':
        new_pwd = request.form.get('new_password', '')
        confirm_pwd = request.form.get('confirm_password', '')
        ok, msg = validate_password(new_pwd)
        if not ok:
            error = msg
        elif new_pwd != confirm_pwd:
            error = "Passwords do not match."
        else:
            db = get_db()
            user = db.execute(
                "SELECT * FROM users WHERE (username=? OR email=?) AND is_active=1 LIMIT 1",
                (identifier, identifier)
            ).fetchone()
            if user:
                db.execute("UPDATE users SET password_hash=? WHERE id=?",
                           (hash_password(new_pwd), user['id']))
                db.commit()
                current_app.logger.info(f"Password reset: {user['username']}")
            db.close()
            # Clear reset session
            session.pop('reset_verified', None)
            session.pop('reset_identifier', None)
            session.pop('reset_otp_display', None)
            return redirect('/auth/login?msg=password_reset')

    return render_template('auth/reset_password.html', identifier=identifier, error=error)


# ── MEMBER SELF-SIGNUP ─────────────────────────────────────────────────────────
@bp.route('/signup', methods=['GET', 'POST'])
def signup():
    from flask import render_template, request, redirect
    from app.database import get_db_wrapped as get_db
    import secrets as _sec

    if request.method == 'POST':
        f = request.form
        phone = f.get('phone', '').strip()
        first_name = f.get('first_name', '').strip()
        last_name = f.get('last_name', '').strip()

        if not phone or not first_name or not last_name:
            return render_template('auth/signup.html',
                error='Please fill in all required fields.',
                form=f)

        db = get_db()
        # Check for duplicate phone
        existing = db.execute(
            "SELECT id FROM registration_requests WHERE phone=? AND status='Pending'",
            (phone,)
        ).fetchone()
        if existing:
            db.close()
            return render_template('auth/signup.html',
                error='A registration request with this phone number is already pending.',
                form=f)

        token = _sec.token_urlsafe(16)
        db.execute(
            """INSERT INTO registration_requests
               (request_token, first_name, last_name, email, phone, gender,
                date_of_birth, address, registration_type, previous_church,
                baptism_date, message, ip_address)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (token, first_name, last_name,
             f.get('email') or None, phone,
             f.get('gender') or None,
             f.get('date_of_birth') or None,
             f.get('address') or None,
             f.get('registration_type', 'New Member'),
             f.get('previous_church') or None,
             f.get('baptism_date') or None,
             f.get('message') or None,
             request.remote_addr)
        )
        db.commit()
        db.close()
        return render_template('auth/signup_success.html',
            name=f"{first_name} {last_name}", token=token)

    return render_template('auth/signup.html', form={})
